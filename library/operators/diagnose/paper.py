# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""PaperReviewDiagnoser (design §5.2, §5.7 step 2): Train feedback -> located, evidence-linked edit plan.

Uses the structured-output template of ``LLMDiagnoser``. Components are rubric dimensions plus
``l0_integrity``; by default each maps to the section files ``main`` includes (and ``main`` itself),
derived from the parent snapshot. The model sees the paper files, the Train section feedback (L0
warnings + General weaknesses), and the evidence whitelist summary. The summary must end with an
``Acceptance checks`` list; a deterministic one is appended when the model omits it."""

import copy
import dataclasses

from corsi.adapters.benchmarks.paper.evidence import EvidenceIndex
from corsi.adapters.benchmarks.paper.judge.rubric import EXPERIMENT_DIMENSIONS, GENERAL_DIMENSIONS
from corsi.adapters.targets.paper import includes
from corsi.contracts.validation import InvalidOperatorOutput
from library.operators.diagnose.llm_diagnoser import LLMDiagnoser

DIMENSIONS = (*GENERAL_DIMENSIONS, *EXPERIMENT_DIMENSIONS, "l0_integrity")

METHOD_INSTRUCTIONS = """The parent is a LaTeX paper refined under frozen evidence. section_feedback
lists, per Train task, the section path, deterministic L0 warnings (undefined or unlisted citations,
numbers absent from the evidence) and the weakest General rubric dimensions with the reviewer's
weaknesses. evidence_whitelist lists the only numbers, citations and claims the paper may use.

- Each finding must name the section file(s) to edit in paths (never evidence files or the
  bibliography) and the rubric dimension(s) or l0_integrity in components.
- observation quotes the evidence: the L0 warning text, the reviewer weakness, or a short exact
  excerpt of the paper. hypothesis states the root cause and the edit scope (which paragraph or
  sentence, and what to remove, weaken, condense or make consistent).
- Check cross-section consistency yourself: numbers in the abstract, experiments and conclusion
  must agree with each other and with the evidence; claims need an evidence entry.
- Never recommend adding numbers, citations or results that are not in evidence_whitelist.
- Prefer two to four focused findings over a whole-paper rewrite.
- The summary ends with a line "Acceptance checks:" followed by "- " bullet lines, one verifiable
  check per finding (for example "the conclusion reports the same speedup as the abstract")."""

NON_PROMPT_SUFFIXES = (".png", ".jpg", ".jpeg", ".pdf", ".eps", ".gif", ".sty", ".cls", ".bst")


def is_prompt_file(path, content):
    if path.lower().endswith(NON_PROMPT_SUFFIXES):
        return False
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


DEFAULT_CHECKS = (
    "the paper still compiles and keeps its section structure",
    "no number or citation key outside the evidence whitelist is introduced",
    "every L0 warning of the edited sections is resolved",
)


class PaperReviewDiagnoser(LLMDiagnoser):
    method_instructions = METHOD_INSTRUCTIONS

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.substrate.configuration import fields

        result = fields(
            config,
            dict(
                components=None,
                main="main.tex",
                history_enabled=False,
                history_max_queries=8,
                history_max_chars=12000,
                evidence_chars=12000,
                output_retries=1,
            ),
        )
        cls(**result)
        return result

    def __init__(
        self,
        components=None,
        main="main.tex",
        history_enabled=False,
        history_max_queries=8,
        history_max_chars=12000,
        evidence_chars=12000,
        output_retries=1,
    ):
        # Validate the shared options with a placeholder mapping; real components may be derived later.
        super().__init__(
            components or {"l0_integrity": [main]},
            history_enabled,
            history_max_queries,
            history_max_chars,
        )
        self.fixed_components = components is not None
        if not isinstance(main, str) or not main.strip():
            raise ValueError("main must be a nonempty path")
        if type(evidence_chars) is not int or evidence_chars < 0:
            raise ValueError("evidence_chars must be a nonnegative integer")
        if type(output_retries) is not int or not 0 <= output_retries <= 3:
            raise ValueError("output_retries must be an integer in [0, 3]")
        self.main, self.evidence_chars, self.output_retries = main, evidence_chars, output_retries

    def components_for(self, parent):
        if self.fixed_components:
            return self.components
        paths = [self.main, *includes(parent.files, self.main)] if self.main in parent.files else []
        if not paths:
            raise ValueError(f"Parent snapshot lacks {self.main}")
        return {d: list(paths) for d in DIMENSIONS}

    def diagnose(self, parent, rollout, ctx):
        bound = copy.copy(self)
        bound.components = self.components_for(parent)
        # Figures and class/style files are read-only and unreadable as text; listing them as metadata
        # instead of decoding them keeps the prompt to the editable paper (real-3: PNGs were 97% of it).
        omitted = {p: c for p, c in parent.files.items() if not is_prompt_file(p, c)}
        bound.omitted_files = [dict(path=p, bytes=len(c)) for p, c in sorted(omitted.items())]
        parent = dataclasses.replace(
            parent, files={p: c for p, c in parent.files.items() if p not in omitted}
        )
        # Real reasoning models occasionally emit malformed JSON; resample instead of failing the attempt.
        for retry in range(self.output_retries + 1):
            call_ctx = (
                ctx
                if retry == 0 or ctx.record is None
                else dataclasses.replace(
                    ctx, record=lambda key, value, n=retry: ctx.record(f"retry-{n}-{key}", value)
                )
            )
            try:
                return LLMDiagnoser.diagnose(bound, parent, rollout, call_ctx)
            except InvalidOperatorOutput:
                if retry == self.output_retries:
                    raise

    def prepare_input(self, parent, rollout, ctx):
        feedback = []
        for item in rollout.get("items", ()):
            fb = item.get("public_feedback")
            if isinstance(fb, dict) and "section" in fb:
                general = fb.get("general") or {}
                weakest = sorted(general.items(), key=lambda kv: kv[1].get("score", 0))[:2]
                feedback.append(
                    dict(
                        task_id=item["task_id"],
                        section=fb["section"],
                        judge_status=fb.get("judge_status"),
                        general_score=fb.get("general_score"),
                        l0_warnings=fb.get("l0_warnings", []),
                        weakest_dimensions={k: v for k, v in weakest},
                    )
                )
        index = EvidenceIndex.from_files(parent.files)
        return dict(
            section_feedback=feedback,
            evidence_whitelist=index.summary(self.evidence_chars),
            omitted_files=getattr(self, "omitted_files", []),
        )

    def finalize(self, result, data):
        if "acceptance checks" in result.summary.lower():
            return result
        checks = "\n".join(f"- {c}" for c in DEFAULT_CHECKS)
        summary = f"{result.summary.rstrip()}\n\nAcceptance checks:\n{checks}\n"
        return type(result)(result.parent_snapshot_id, summary, result.findings)
