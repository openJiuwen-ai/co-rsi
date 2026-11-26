# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""PaperSectionMutator (design §5.2, D-01, D-02): one LLM call producing a localized LaTeX patch.

The prompt sees only the sections the diagnosis located, plus the abstract carrier (``main``), the
introduction / conclusion it must stay consistent with, the evidence whitelist summary and the
deterministic L0 warnings of those files. Operations are restricted: ``replace`` on editable files in
that scope, ``write`` only on existing section files, no ``delete``, and a bounded number of changed
lines. Any violation, an empty patch or a diagnosis without paths is a mutation failure."""

import difflib
import re
from dataclasses import asdict

from corsi.adapters.benchmarks.paper.evidence import EvidenceIndex, check_citations, check_numbers
from corsi.adapters.targets.paper import includes
from corsi.contracts.validation import InvalidOperatorOutput
from library.operators.optimize.llm_patch_mutator import FileOperationError, LLMPatchMutator

# Section-level writing guidance (D-02: borrowed idea, self-written text; no external code imported).
SECTION_GUIDES = {
    "abstract": "State the problem, the method in one sentence, and the headline results exactly as "
    "recorded in the evidence. Every number must match the body and the conclusion.",
    "introduction": "Motivate the problem, state the contributions as a short list, and make only claims "
    "that the paper supports. Remove or weaken claims that have no evidence entry.",
    "related": "Group prior work by idea, say how this work differs, and avoid repeating the same point. "
    "Cite only keys that are in the bibliography and the citation whitelist.",
    "method": "Define notation before use, describe the procedure so it can be reproduced, and keep "
    "claims about complexity or behaviour consistent with the experiments.",
    "experiments": "Describe setup, baselines and metrics before results; report numbers exactly as in "
    "the evidence, with their settings; do not generalize beyond the measured conditions.",
    "conclusion": "Summarize contributions and results consistently with the abstract and experiments; "
    "state limitations; introduce no new results.",
}
_KINDS = (
    ("intro", "introduction"),
    ("related", "related"),
    ("background", "related"),
    ("method", "method"),
    ("approach", "method"),
    ("experiment", "experiments"),
    ("result", "experiments"),
    ("evaluation", "experiments"),
    ("conclu", "conclusion"),
    ("discussion", "conclusion"),
    ("abstract", "abstract"),
)
_LINK_KINDS = ("introduction", "conclusion")

METHOD_INSTRUCTIONS = """This is a LaTeX paper refined under frozen evidence. The data record adds
findings (located edits with rubric dimensions), acceptance_checks, evidence_whitelist, l0_warnings
and, when enabled, section_guides keyed by visible file path.

- Edit only the visible editable files and stay within the scope the findings describe. The abstract
  lives in the main file; introduction and conclusion are visible so that cross-section statements
  can be kept consistent.
- Use only numbers and citation keys from evidence_whitelist. Never introduce a new number, citation
  key, figure, table or label. Resolve l0_warnings by removing or rewording, not by inventing data.
- Prefer replace with a short, unique old_text. Use write only to rewrite an existing section file.
  Never delete files. Keep the LaTeX compilable and the document structure unchanged.
- Do not mention file names, snapshot identifiers or the optimization framework in the paper text.
- An empty operations list is treated as a failed mutation; propose the smallest justified edit."""

SELF_CRITIQUE = """
Before answering, check each operation against every acceptance check and the evidence whitelist,
and drop any operation that fails a check."""


def section_kind(path: str, main: str = "main.tex") -> str | None:
    if path == main:
        return "abstract"
    stem = path.rsplit("/", 1)[-1].lower()
    return next((kind for key, kind in _KINDS if key in stem), None)


def changed_lines(old: str, new: str) -> int:
    return sum(1 for line in difflib.ndiff(old.splitlines(), new.splitlines()) if line[:1] in "+-")


class _Scoped:
    """Candidate view whose listing is limited to the prompt scope; everything else delegates."""

    def __init__(self, candidate, paths):
        self._candidate, self._paths = candidate, tuple(paths)

    def list_paths(self):
        return self._paths

    def __getattr__(self, name):
        return getattr(self._candidate, name)


class PaperSectionMutator(LLMPatchMutator):
    method_instructions = METHOD_INSTRUCTIONS

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.substrate.configuration import fields

        result = fields(
            config,
            dict(
                evidence_chars=12000,
                section_guides=True,
                self_critique=False,
                max_patch_lines=400,
                main="main.tex",
                bib="refs.bib",
            ),
            ("objective",),
        )
        cls(**result)
        return result

    def __init__(
        self,
        objective,
        evidence_chars=12000,
        section_guides=True,
        self_critique=False,
        max_patch_lines=400,
        main="main.tex",
        bib="refs.bib",
    ):
        super().__init__(objective, evidence_chars)
        for key, value in (("section_guides", section_guides), ("self_critique", self_critique)):
            if type(value) is not bool:
                raise ValueError(f"{key} must be a boolean")
        if type(max_patch_lines) is not int or max_patch_lines < 1:
            raise ValueError("max_patch_lines must be a positive integer")
        for key, value in (("main", main), ("bib", bib)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{key} must be a nonempty path")
        self.section_guides, self.self_critique = section_guides, self_critique
        self.max_patch_lines, self.main, self.bib = max_patch_lines, main, bib

    def prompt(self):
        return super().prompt() + (SELF_CRITIQUE if self.self_critique else "")

    # ------------------------------------------------------------------ scope

    def _text(self, candidate, path):
        return candidate.read_bytes(path).decode("utf-8", "replace")

    def sections(self, candidate):
        visible = set(candidate.list_paths())
        if self.main not in visible:
            return []
        files = dict.fromkeys(visible, b"")
        files[self.main] = candidate.read_bytes(self.main)
        return includes(files, self.main)

    def scope(self, candidate, diagnosis):
        """Located paths + abstract carrier + introduction/conclusion, in a stable order."""
        visible = set(candidate.list_paths())
        located = [p for f in getattr(diagnosis, "findings", ()) for p in f.paths]
        located = [
            p for p in dict.fromkeys(located) if p in visible and candidate.access(p) == "editable"
        ]
        if not located:
            raise InvalidOperatorOutput(
                "Paper mutation requires findings located on editable files "
                "(no whole-paper rewrite)"
            )
        linked = [p for p in self.sections(candidate) if section_kind(p, self.main) in _LINK_KINDS]
        main = [self.main] if self.main in visible else []
        return list(dict.fromkeys([*located, *main, *linked]))

    def optimize(self, candidate, diagnosis, ctx):
        return super().optimize(
            _Scoped(candidate, self.scope(candidate, diagnosis)), diagnosis, ctx
        )

    # ------------------------------------------------------------------ prompt data

    def _evidence_files(self, candidate):
        files = {}
        full = getattr(
            candidate, "_candidate", candidate
        )  # evidence is outside the prompt file scope
        for path in full.list_paths():
            if path.startswith("evidence/") or path == self.bib:
                files[path] = candidate.read_bytes(path)
        return files

    def extend_input(self, data, candidate, diagnosis, ctx):
        evidence = self._evidence_files(candidate)
        index = EvidenceIndex.from_files(evidence)
        bib = evidence.get(self.bib, b"").decode("utf-8", "replace")
        warnings = []
        for path in candidate.list_paths():
            tex = self._text(candidate, path)
            warnings += [
                str(v)
                for v in (*check_citations(tex, bib, index, path), *check_numbers(tex, index, path))
            ]
        data = dict(
            data,
            findings=[asdict(f) for f in diagnosis.findings],
            acceptance_checks=self.acceptance_checks(diagnosis.summary),
            evidence_whitelist=index.summary(self.evidence_chars),
            l0_warnings=warnings[:50],
        )
        if self.section_guides:
            guides = {
                p: SECTION_GUIDES[k]
                for p in candidate.list_paths()
                if (k := section_kind(p, self.main)) in SECTION_GUIDES
            }
            data["section_guides"] = guides
        return data

    @staticmethod
    def acceptance_checks(summary: str) -> list:
        """Bullet lines under an 'Acceptance checks' heading of the diagnosis summary."""
        match = re.search(r"(?im)^#*\s*acceptance checks?\s*:?\s*$", summary)
        if not match:
            return []
        checks = []
        for line in summary[match.end() :].splitlines():
            if re.match(r"^\s*#", line):
                break
            item = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip()
            if item:
                checks.append(item)
        return checks

    # ------------------------------------------------------------------ operation policy

    def validate_operations(self, candidate, operations):
        if not operations:
            raise FileOperationError("Empty paper patch")
        scope, sections = set(candidate.list_paths()), set(self.sections(candidate))
        current, total = {}, 0
        for operation in operations:
            op, path = operation["op"], operation["path"]
            if op == "delete":
                raise FileOperationError(f"delete is not allowed: {path}")
            if path not in scope or candidate.access(path) != "editable":
                raise FileOperationError(f"{op} outside the editable paper scope: {path}")
            if op == "write" and path not in sections:
                raise FileOperationError(f"write is limited to existing section files: {path}")
            if path not in current:
                current[path] = self._text(candidate, path)
            if op == "write":
                total += changed_lines(current[path], operation["content"])
                current[path] = operation["content"]
            else:
                total += changed_lines(operation["old_text"], operation["new_text"])
                current[path] = current[path].replace(
                    operation["old_text"], operation["new_text"], 1
                )
            if total > self.max_patch_lines:
                raise FileOperationError(
                    f"Patch changes {total} lines > max_patch_lines={self.max_patch_lines}"
                )
