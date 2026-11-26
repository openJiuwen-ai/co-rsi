# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""PaperIntegrityGuard: L0 hard checks before any Judge call (surface -> compile -> citations -> numbers ->
figures -> structure -> diff size). Any hard failure rejects; chktex warnings are soft and only reported."""

import difflib
import json
import re
import tempfile
from pathlib import Path

from corsi.adapters.benchmarks.paper.evidence import (
    EVIDENCE_DIR,
    EvidenceIndex,
    check_citations,
    check_numbers,
)
from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision
from corsi.substrate.configuration import ConfigurationError, fields, number, text
from library.operators.filter import _paper_latex as latex

READONLY_PREFIXES = (EVIDENCE_DIR, "private/")
_INCLUDE = re.compile(r"\\(?:input|include)\{([^}]+)\}")
_GRAPHICS = re.compile(r"\\includegraphics\*?(?:\[[^\]]*\])?\{([^}]+)\}")
_LABEL = re.compile(r"\\label\{([^}]+)\}")
_REF = re.compile(r"\\(?:ref|eqref|autoref|cref|Cref|pageref)\{([^}]+)\}")
_ENV = re.compile(r"\\(begin|end)\{([^}]+)\}")
_GRAPHIC_EXT = ("", ".pdf", ".png", ".jpg", ".jpeg", ".eps")


def _tex_files(files):
    return {p: b.decode("utf-8", "replace") for p, b in files.items() if p.endswith(".tex")}


def _uncomment(tex):
    return re.sub(r"(?<!\\)%.*", "", tex)


def _lines(tex, pos):
    return tex.count("\n", 0, pos) + 1


class PaperIntegrityGuard(FilterOperator):
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        r = fields(
            config,
            dict(
                image="paper-tex:min",
                build_timeout=180,
                max_diff_ratio=0.3,
                main="main.tex",
                bib="refs.bib",
                cache_dir=".paper_cache",
                compile=True,
            ),
        )
        text(r["image"], "image")
        text(r["main"], "main")
        text(r["bib"], "bib")
        number(r["build_timeout"], "build_timeout")
        number(r["max_diff_ratio"], "max_diff_ratio")
        if r["max_diff_ratio"] > 1:
            raise ConfigurationError("max_diff_ratio", "Number outside allowed range")
        if type(r["compile"]) is not bool:
            raise ConfigurationError("compile", "Expected a boolean")
        r["cache_dir"] = str((Path(base_dir) / text(r["cache_dir"], "cache_dir")).resolve())
        return r

    def __init__(
        self,
        image="paper-tex:min",
        build_timeout=180,
        max_diff_ratio=0.3,
        main="main.tex",
        bib="refs.bib",
        cache_dir=".paper_cache",
        compile=True,
        builder=None,
    ):
        self.image, self.build_timeout, self.max_diff_ratio = image, build_timeout, max_diff_ratio
        self.main, self.bib, self.cache_dir, self.compile = main, bib, Path(cache_dir), compile
        self.builder = builder or latex.build

    # ------------------------------------------------------------------ checks (each returns hard failures)

    def check_surface(self, parent, candidate, diff):
        out = [
            f"surface: {c.path} ({c.kind}) is read-only"
            for c in diff
            if c.path.startswith(READONLY_PREFIXES) or c.path == self.bib
        ]
        for p in set(parent.files) | set(candidate.files):
            if (p.startswith(READONLY_PREFIXES) or p == self.bib) and parent.files.get(
                p
            ) != candidate.files.get(p):
                out.append(f"surface: {p} differs from parent")
        if self.main not in candidate.files:
            out.append(f"surface: {self.main} missing")
        return sorted(set(out))

    def check_compile(self, candidate, inherited_cites=frozenset(), inherited_refs=frozenset()):
        if not self.compile:
            return [], [], None
        with tempfile.TemporaryDirectory(prefix="paper-guard-") as tmp:
            root = Path(tmp)
            for p, b in candidate.files.items():
                if not p.startswith("private/"):
                    (root / p).parent.mkdir(parents=True, exist_ok=True)
                    (root / p).write_bytes(b)
            r = self.builder(
                root,
                image=self.image,
                timeout=self.build_timeout,
                cache_dir=self.cache_dir,
                main=self.main,
            )
        hard = []
        if r.timed_out:
            hard.append(f"compile: timed out after {self.build_timeout}s")
        elif not r.ok:
            hard.append(
                "compile: failed: " + "; ".join(r.errors[:3]) if r.errors else "compile: failed"
            )
        hard += [
            f"compile: undefined reference {k}" for k in r.undefined_refs if k not in inherited_refs
        ]
        hard += [
            f"compile: undefined citation {k}"
            for k in r.undefined_citations
            if k not in inherited_cites
        ]
        return hard, r.chktex_warnings[:20], r

    def citation_violations(self, view, index):
        bib = view.files.get(self.bib, b"").decode("utf-8", "replace")
        return [
            v
            for p, t in sorted(_tex_files(view.files).items())
            for v in check_citations(t, bib, index, p)
        ]

    def check_citations(self, parent, candidate, index):
        """Hard-fail citation problems the parent did not already have (pre-existing defects are the
        Worker's job to fix, not a reason to reject unrelated edits)."""
        inherited = {(v.kind, v.value) for v in self.citation_violations(parent, index)}
        return [
            f"citation: {v}"
            for v in self.citation_violations(candidate, index)
            if (v.kind, v.value) not in inherited
        ]

    def check_numbers(self, parent, candidate, index):
        """Hard-fail numbers outside the whitelist that the parent did not already contain."""

        def violations(view):
            return [
                v
                for p, t in sorted(_tex_files(view.files).items())
                for v in check_numbers(t, index, p)
            ]

        inherited = {v.value for v in violations(parent)}
        return [f"number: {v}" for v in violations(candidate) if v.value not in inherited]

    def figure_violations(self, view):
        """(key, message) pairs: missing graphics files and \\ref without a matching \\label."""
        texs = {p: _uncomment(t) for p, t in _tex_files(view.files).items()}
        out = []
        labels = {m for t in texs.values() for m in _LABEL.findall(t)}
        for p, t in sorted(texs.items()):
            for m in _GRAPHICS.finditer(t):
                target = m.group(1).strip()
                if not any(target + ext in view.files for ext in _GRAPHIC_EXT):
                    out.append(
                        (
                            ("graphic", target),
                            f"figure: {target} not found at {p}:{_lines(t, m.start())}",
                        )
                    )
            for m in _REF.finditer(t):
                for k in m.group(1).split(","):
                    if k.strip() and k.strip() not in labels:
                        out.append(
                            (
                                ("ref", k.strip()),
                                f"figure: \\ref{{{k.strip()}}} has no \\label at {p}:{_lines(t, m.start())}",
                            )
                        )
        return out

    def check_figures(self, parent, candidate):
        inherited = {k for k, _ in self.figure_violations(parent)}
        return [msg for k, msg in self.figure_violations(candidate) if k not in inherited]

    def check_structure(self, parent, candidate):
        out = []
        ptex, ctex = (_tex_files(v.files) for v in (parent, candidate))

        def includes(texs):
            return {i.strip() for t in texs.values() for i in _INCLUDE.findall(_uncomment(t))}

        for gone in sorted(includes(ptex) - includes(ctex)):
            out.append(f"structure: section {gone} no longer included")
        main = _uncomment(ctex.get(self.main, ""))
        for env in ("document", "abstract"):
            if (
                f"\\begin{{{env}}}" in _uncomment(ptex.get(self.main, ""))
                and f"\\begin{{{env}}}" not in main
            ):
                out.append(f"structure: {env} environment removed from {self.main}")
        for p, t in sorted(ctex.items()):
            stack = []
            for m in _ENV.finditer(_uncomment(t)):
                kind, env = m.groups()
                if kind == "begin":
                    stack.append(env)
                elif not stack or stack.pop() != env:
                    out.append(
                        f"structure: unbalanced \\end{{{env}}} at {p}:{_lines(t, m.start())}"
                    )
                    break
            else:
                if stack:
                    out.append(f"structure: unclosed \\begin{{{stack[-1]}}} in {p}")
        return out

    def check_diff_size(self, parent, candidate):
        ptex, ctex = (_tex_files(v.files) for v in (parent, candidate))
        total = sum(len(t.splitlines()) for t in ptex.values()) or 1
        changed = 0
        for p in set(ptex) | set(ctex):
            for line in difflib.unified_diff(
                ptex.get(p, "").splitlines(), ctex.get(p, "").splitlines(), n=0
            ):
                if line[:1] in "+-" and not line.startswith(("+++", "---")):
                    changed += 1
        ratio = changed / (2 * total)
        return (
            [f"diff: changed-line ratio {ratio:.3f} exceeds {self.max_diff_ratio}"]
            if ratio > self.max_diff_ratio
            else []
        ), round(ratio, 4)

    # ------------------------------------------------------------------ operator

    def check(self, parent, candidate, diff, rollout, ctx):
        report = {"failures": [], "warnings": []}

        def stop(stage, failures):
            report["failures"] = failures
            report["stage"] = stage
            return Decision(False, json.dumps(report, ensure_ascii=False))

        if failures := self.check_surface(parent, candidate, diff):
            return stop("surface", failures)
        index = EvidenceIndex.from_files(parent.files)
        # cheap text checks first: no docker run for candidates that are already invalid
        for stage, failures in (
            ("citations", self.check_citations(parent, candidate, index)),
            ("numbers", self.check_numbers(parent, candidate, index)),
            ("figures", self.check_figures(parent, candidate)),
            ("structure", self.check_structure(parent, candidate)),
        ):
            if failures:
                return stop(stage, failures)
        failures, report["diff_ratio"] = self.check_diff_size(parent, candidate)
        if failures:
            return stop("diff", failures)
        inherited_cites = {v.value for v in self.citation_violations(parent, index)}
        inherited_refs = {k[1] for k, _ in self.figure_violations(parent) if k[0] == "ref"}
        hard, report["warnings"], build = self.check_compile(
            candidate, inherited_cites, inherited_refs
        )
        if build is not None:
            report["build"] = {"key": build.key, "pages": build.pages, "cached": build.cached}
        if hard:
            return stop("compile", hard)
        report["stage"] = "passed"
        return Decision(True, json.dumps(report, ensure_ascii=False))
