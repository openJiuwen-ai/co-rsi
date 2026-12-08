#!/usr/bin/env python3
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Preview or execute the repository's Python test plan."""

import argparse
import ast
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from time import perf_counter

PLAN_LOG = logging.getLogger(__name__ + ".plan")
ROOT = Path(__file__).resolve().parent.parent
UT = "tests/unit_tests/"
ST = "tests/system_tests/"
DOCUMENT_UT = UT + "test_managed_documents.py"
RULES = "scripts/ut_selection.json"
SELECTOR = "scripts/select_ut.py"
DOC_FILES = {
    "README.md",
    "README.zh.md",
    "CONTRIBUTING.md",
    "CLAUDE.md",
    "AGENTS.md",
    "agent-text-inventory.md",
    "tests/README.md",
}
CODE_ROOTS = ("src/corsi/", "library/", "adapters/", "examples/", "experiments/", "plugins/")
PYTEST = ("-m", "pytest", "-v", "-n", "2", "--dist=worksteal")
RULE_FAILURE = 7


class RuleError(ValueError):
    pass


def git_executable():
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("git executable not found")
    return str(Path(executable).absolute())


def git(root, *args):
    return subprocess.check_output([git_executable(), *args], cwd=root, stderr=subprocess.PIPE)


def names(data):
    return [os.fsdecode(part) for part in data.split(b"\0")[:-1]]


def inventory(root):
    paths = names(git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"))
    return {path for path in paths if checkout_file(root, path)}


def checkout_file(root, path):
    file = root / path
    return file.is_file() and file.resolve() == file


def diff(root, *revisions):
    records = iter(names(git(root, "diff", "--name-status", "-z", "-M", "--no-ext-diff", *revisions, "--")))
    for status in records:
        path = next(records)
        if status.startswith("R"):
            yield "D", path
            yield "A", next(records)
        elif status.startswith("C"):
            yield "M", path
            yield "A", next(records)
        else:
            yield status, path


def resolve(root, rev):
    return git(root, "rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}").decode().strip()


def changes_for(root, base, head):
    if head is None:
        changes = list(diff(root, "HEAD"))
        changes.extend(("A", path) for path in names(git(root, "ls-files", "-z", "--others", "--exclude-standard")))
        return changes
    try:
        return list(diff(root, resolve(root, base), head))
    except subprocess.CalledProcessError:
        return None


def matches(path, pattern):
    return path.startswith(pattern) if pattern.endswith("/") else path == pattern.partition("::")[0]


def test_file(path, prefix):
    name = PurePosixPath(path).name
    return path.startswith(prefix) and name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def deduplicate(targets):
    targets = set(targets)
    selected = []
    for target in targets:
        path = target.partition("::")[0]
        parents = (other for other in targets if other != target and "::" not in other)
        if not any(matches(path, parent) for parent in parents):
            selected.append(target)
    return sorted(selected)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise RuleError(f"duplicate field or group name {key!r}")
        result[key] = value
    return result


def fields(value, expected, label):
    if not isinstance(value, dict) or value.keys() != expected:
        raise RuleError(f"{label}: expected fields {sorted(expected)}")


def entries(value, label, paths, *, tests=False, empty=False):
    if not isinstance(value, list) or (not value and not empty):
        raise RuleError(f"{label}: expected {'a list' if empty else 'a nonempty list'}")
    seen = set()
    for item in value:
        if not isinstance(item, str) or item in seen:
            raise RuleError(f"{label}: invalid or duplicate entry {item!r}")
        seen.add(item)
        path = item
        normalized = PurePosixPath(path)
        canonical = normalized.as_posix() == path.removesuffix("/") and path not in {".", "./", ""}
        relative = not normalized.is_absolute() and ".." not in normalized.parts
        forbidden = any(marker in item for marker in ("\\", "\0", "::"))
        if forbidden or not relative or not canonical:
            raise RuleError(f"{label}: invalid repository path or node {item!r}")
        valid_target = test_file(path, UT) or (path.startswith(UT) and path.endswith("/"))
        if tests and not valid_target:
            raise RuleError(f"{label}: expected a UT target, got {item!r}")
        available = paths if not tests else {candidate for candidate in paths if test_file(candidate, UT)}
        if not any(matches(candidate, path) for candidate in available):
            raise RuleError(f"{label}: no matching file for {item!r}")


def load_rules(root, paths, *, rules_root=None):
    rules_root = rules_root or root
    if not checkout_file(rules_root, RULES):
        raise RuleError(f"{RULES}: expected a regular repository file")
    try:
        rules = json.loads((rules_root / RULES).read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except (OSError, ValueError) as exc:
        raise RuleError(f"{RULES}: {exc}") from exc
    if isinstance(rules, dict):
        rules.pop("enabled_scopes", None)  # Historical PR snapshots carried this rollout setting.
    fields(rules, {"base", "groups"}, RULES)
    entries(rules["base"], "base", paths, tests=True, empty=True)
    if any(target.endswith("/") for target in rules["base"]):
        raise RuleError("base: register individual UT files, not directories")
    groups = rules["groups"]
    if not isinstance(groups, dict):
        raise RuleError("groups: expected named groups")
    for name, group in groups.items():
        if not name.strip():
            raise RuleError("groups: empty group name")
        label = f"groups.{name}"
        fields(group, {"sources", "tests"}, label)
        entries(group["sources"], f"{label}.sources", paths)
        entries(group["tests"], f"{label}.tests", paths, tests=True)
    return rules


def rule_targets(rules):
    return set(rules["base"]).union(*(group["tests"] for group in rules["groups"].values()))


# Collect each declared target independently within one pytest process. A directory
# with zero items must fail even if another target collected successfully.
COLLECT = """
import json
import pytest
import sys

class Collector:
    def pytest_collection_finish(self, session):
        with open(sys.argv[1], "w", encoding="utf-8") as output:
            json.dump([item.nodeid for item in session.items], output)

sys.exit(pytest.main(["-o", "addopts=", "--collect-only", "-q", *sys.argv[2:]], plugins=[Collector()]))
"""


def check_collection(root, targets):
    if not targets:
        return
    with tempfile.TemporaryDirectory(prefix="corsi-ut-collect-") as tmp:
        report = Path(tmp) / "nodes.json"
        result = subprocess.run(
            [sys.executable, "-c", COLLECT, str(report), *deduplicate(targets)],
            capture_output=True,
            text=True,
            cwd=root,
            check=False,
        )
        nodes = json.loads(report.read_text(encoding="utf-8")) if report.exists() else []
    missing = [
        target
        for target in sorted(targets)
        if not any(node == target if "::" in target else matches(node.partition("::")[0], target) for node in nodes)
    ]
    if result.returncode or missing:
        raise RuleError(
            f"pytest collection exit={result.returncode}; missing targets={missing!r}\n"
            + (result.stdout + result.stderr if result.returncode else "")
        )


def module(path):
    parts = PurePosixPath(path.removeprefix("src/")).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def imports(tree, path, modules, packages):
    package = module(path).split(".")
    if not path.endswith("/__init__.py"):
        package.pop()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets = [item.name for item in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level > len(package):
                continue
            prefix = package[: len(package) - node.level + 1] if node.level else []
            parent = ".".join([*prefix, *([node.module] if node.module else [])])
            targets = [parent, *(f"{parent}.{item.name}" for item in node.names)]
        else:
            continue
        for target in targets:
            if target in modules:
                yield target
            parts = target.split(".")
            for depth in range(1, len(parts)):
                ancestor = ".".join(parts[:depth])
                if ancestor in packages:
                    yield ancestor


def reverse_imports(root, paths, changed):
    python_files = {
        path for path in paths if path.endswith(".py") and path.startswith((*CODE_ROOTS, UT, "tests/support/"))
    }
    modules = {module(path) for path in python_files | changed}
    packages = {module(path) for path in python_files | changed if path.endswith("/__init__.py")}
    reverse = defaultdict(set)
    for path in sorted(python_files):
        try:
            tree = ast.parse((root / path).read_bytes(), filename=path)
        except (SyntaxError, OSError, ValueError) as exc:
            raise ValueError(f"{path}: import analysis failed: {exc}") from exc
        for imported in imports(tree, path, modules, packages):
            if imported != module(path):
                reverse[imported].add(path)
    return reverse


def mirror(path):
    for root in CODE_ROOTS:
        if path.startswith(root):
            relative = PurePosixPath(path.removeprefix(root) if root == "src/corsi/" else path)
            return UT + str(relative.with_name("test_" + relative.name))
    return None


@dataclass
class Plan:
    reasons: dict = field(default_factory=lambda: defaultdict(set))
    fallback: list = field(default_factory=list)
    system: set = field(default_factory=set)
    collection_targets: list = field(default_factory=list)
    rule_error: str | None = None
    product: bool = False

    @property
    def candidate(self):
        return deduplicate(self.reasons)

    @property
    def targets(self):
        unit = self.candidate
        if self.product and (self.fallback or self.rule_error):
            unit = [UT]
        return unit


def documentation(path):
    return path in DOC_FILES or path.startswith(("docs/", ".agents/agent-docs/")) and path.endswith(".md")


def shared(path):
    return path in {
        RULES,
        SELECTOR,
        "pyproject.toml",
        "uv.lock",
        "pytest.ini",
        ".pytest.ini",
        "setup.cfg",
        "tox.ini",
    } or PurePosixPath(path).name in {"conftest.py", "pytest_plugins.py"}


def automatic_matches(path, paths, python_changes, reverse):
    found = defaultdict(set)
    if path in paths and test_file(path, UT):
        found[path].add("changed UT")
    if path in python_changes:
        mirrored = mirror(path)
        if mirrored in paths:
            found[mirrored].add("mirror")
        for importer in reverse.get(module(path), ()):
            if test_file(importer, UT):
                found[importer].add("direct import")
            for test in reverse.get(module(importer), ()):
                if test_file(test, UT):
                    found[test].add(f"two-hop import via {importer}")
    return found


def check_group_overlap(root, paths, groups):
    python_paths = {path for path in paths if path.endswith(".py") and not shared(path)}
    reverse = reverse_imports(root, paths, python_paths)
    all_pairs = set()
    all_hits = set()
    redundant = []
    for name, group in groups.items():
        targets = {path for path in paths if test_file(path, UT) and any(matches(path, t) for t in group["tests"])}
        sources = {path for path in paths if any(matches(path, source) for source in group["sources"])}
        pairs = {(source, target) for source in sources for target in targets}
        hits = set()
        complete = True
        for path in sources | targets:
            found = targets.intersection(automatic_matches(path, paths, python_paths, reverse))
            if found != targets:
                complete = False
            if path in sources:
                hits.update((path, target) for target in found)
        all_pairs.update(pairs)
        all_hits.update(hits)
        if complete:
            redundant.append(f"groups.{name}: all targets already selected automatically for every trigger")
        elif len(hits) * 100 >= len(pairs) * 60:
            logging.getLogger(__name__).warning(
                f"Review groups.{name}: overlap {len(hits)}/{len(pairs)} (threshold 60%). "
                "Verify the remaining dynamic bindings and narrow the group if unnecessary.",
            )
    if all_pairs and len(all_hits) * 100 >= len(all_pairs) * 20:
        logging.getLogger(__name__).warning(
            f"Review all groups: overlap {len(all_hits)}/{len(all_pairs)} (threshold 20%). "
            "Audit dynamic bindings across the table.",
        )
    if redundant:
        raise RuleError("\n".join(redundant))


def select(root, paths, changes, rules, rule_error=None):
    plan = Plan(rule_error=rule_error)
    if changes is None:
        plan.product = True
        plan.fallback.append("incremental Git diff unavailable")
        return plan
    product = set()
    for status, path in changes:
        if test_file(path, ST):
            if status == "D":
                PLAN_LOG.info("Deleted ST: %s", path)
            elif path in paths:
                plan.system.add(path)
            continue
        if status == "T" and not path.startswith(".agents/skills/"):
            plan.fallback.append(f"{path}: Git file type changed")
            product.add(path)
        if documentation(path):
            plan.reasons[DOCUMENT_UT].add(f"{path}: documentation")
            continue
        if path.startswith(".agents/skills/"):
            continue
        elif status != "T":
            product.add(path)
            if shared(path) or (status == "D" and test_file(path, UT)):
                plan.fallback.append(f"{path}: shared test input or removed UT")
            elif status != "D" and (status not in {"A", "M"} or path not in paths):
                plan.fallback.append(f"{path}: unsupported or missing checkout file ({status})")
    plan.product = bool(product or rule_error)
    if rules is None:
        return plan

    for target in rules["base"]:
        plan.reasons[target].add("base")
    python_changes = {path for path in product if path.endswith(".py") and not shared(path)}
    reverse = {}
    if python_changes:
        try:
            reverse = reverse_imports(root, paths, python_changes)
        except ValueError as exc:
            plan.fallback.append(str(exc))
            reverse = {}
    for path in sorted(product):
        found = automatic_matches(path, paths, python_changes, reverse)
        for name, group in rules["groups"].items():
            if any(matches(path, item) for item in (*group["sources"], *group["tests"])):
                for target in group["tests"]:
                    found[target].add(f"group {name}")
        for target, reasons in found.items():
            plan.reasons[target].update(f"{path}: {reason}" for reason in reasons)
        if not found and not shared(path):
            plan.fallback.append(f"{path}: no UT association")
    return plan


def print_plan(plan, targets):
    for target, reasons in sorted(plan.reasons.items()):
        for reason in sorted(reasons):
            PLAN_LOG.info("  %r <- %s", target, reason)
    PLAN_LOG.info("Candidate UT: %r", plan.candidate)
    for reason in plan.fallback:
        PLAN_LOG.info("Full UT: %s", reason)
    if plan.rule_error:
        PLAN_LOG.info("Rule validation failed: %s", plan.rule_error)
    if plan.system:
        PLAN_LOG.info("Local ST: %r", sorted(plan.system))
    PLAN_LOG.info("Execution targets: %r", targets)


def plan_for(root, paths, changes, *, collect, rules_root=None, full_check=False):
    try:
        rules = load_rules(root, paths, rules_root=rules_root)
        if full_check:
            check_group_overlap(root, paths, rules["groups"])
        targets = rule_targets(rules)
        if changes is not None and not any(shared(path) for _, path in changes):
            targets = {target for target in targets if any(matches(path, target) for _, path in changes)}
        if collect:
            check_collection(root, targets)
    except RuleError as exc:
        return select(root, paths, changes, None, str(exc))
    plan = select(root, paths, changes, rules)
    plan.collection_targets = sorted(targets)
    return plan


def head_preview(root, head, changes, *, replay):
    # Git's archive may honor export-ignore. Populate the exact Git tree instead.
    with tempfile.TemporaryDirectory(prefix="corsi-ut-head-") as tmp:
        temporary = Path(tmp).resolve()
        snapshot = temporary / "tree"
        snapshot.mkdir()
        env = {**os.environ, "GIT_INDEX_FILE": str(temporary / "index")}
        subprocess.run([git_executable(), "read-tree", head], cwd=root, env=env, check=True, capture_output=True)
        subprocess.run(
            [git_executable(), "checkout-index", "--all", f"--prefix={snapshot}/"],
            cwd=root,
            env=env,
            check=True,
            capture_output=True,
        )
        paths = {
            path
            for path in names(git(root, "ls-tree", "-r", "--name-only", "-z", head))
            if checkout_file(snapshot, path)
        }
        return plan_for(snapshot, paths, changes, collect=False, rules_root=root if replay else None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--preview", action="store_true")
    modes.add_argument("--ci-run", action="store_true", help="execute CI targets with pytest options after --")
    modes.add_argument("--run", action="store_true")
    modes.add_argument("--ci-plan", type=Path, metavar="FILE", help="write a CI plan without collecting tests")
    modes.add_argument("--check-rules", action="store_true")
    parser.add_argument("--light", action="store_true", help="check rule schema and paths only")
    parser.add_argument("--base", help="comparison baseline commit")
    parser.add_argument("--head", help="commit under test")
    parser.add_argument("--replay", action="store_true", help="preview a historical head using the current rules")
    argv = list(sys.argv[1:] if argv is None else argv)
    pytest_options = []
    if "--" in argv:
        split = argv.index("--")
        pytest_options, argv = argv[split + 1:], argv[:split]
    args = parser.parse_args(argv)
    if pytest_options and not args.ci_run:
        parser.error("pytest options require --ci-run")
    if args.ci_plan or args.ci_run:
        if not args.head:
            parser.error("CI modes require --head")
    elif (args.base is None) != (args.head is None) or (args.check_rules and args.head is not None):
        parser.error("--base and --head must be paired and are for preview or run")
    if args.light and not args.check_rules:
        parser.error("--light requires --check-rules")
    if args.replay and (not args.preview or args.head is None):
        parser.error("--replay requires --preview with --base and --head")
    started = perf_counter()
    try:
        if args.check_rules:
            paths = inventory(ROOT)
            rules = load_rules(ROOT, paths)
            if not args.light:
                check_group_overlap(ROOT, paths, rules["groups"])
                check_collection(ROOT, rule_targets(rules))
            PLAN_LOG.info("UT selection rules valid")
            return 0
        head = resolve(ROOT, args.head) if args.head is not None else None
        requires_checkout = args.run or args.ci_plan or args.ci_run
        current = resolve(ROOT, "HEAD") if head is not None else None
        if requires_checkout and head != current:
            parser.error(f"expected --head {head}, checked out HEAD {current}")
        changes = None if (args.ci_plan or args.ci_run) and args.base is None else changes_for(ROOT, args.base, head)
        workspace = []
        if requires_checkout and head is not None:
            workspace = changes_for(ROOT, None, None)
            for status, path in workspace:
                PLAN_LOG.info("Workspace change: %s %r", status, path)
            if changes is not None:
                by_path = {path: status for status, path in changes}
                by_path.update((path, status) for status, path in workspace)
                changes = [(status, path) for path, status in by_path.items()]
        if changes == []:
            parser.error("empty Git diff")
        check_rules = changes is None or any(path in {RULES, SELECTOR} for _, path in changes)
        use_workspace = head is None or requires_checkout
        if not use_workspace and head == current and not args.replay:
            use_workspace = not changes_for(ROOT, None, None)
        if use_workspace and not args.replay:
            paths = inventory(ROOT)
            plan = plan_for(ROOT, paths, changes, collect=not args.ci_plan, full_check=args.ci_run and check_rules)
            if changes is None:
                plan.system.update(path for _, path in workspace if path in paths and test_file(path, ST))
        else:
            plan = head_preview(ROOT, head, changes, replay=args.replay)
            if args.replay:
                PLAN_LOG.info("Replay uses the current rules against files from --head")
            PLAN_LOG.info("Historical preview: pytest collection was not run")
    except subprocess.CalledProcessError as exc:
        logging.getLogger(__name__).error("Git input error: %s", exc.stderr.decode(errors="replace").strip())
        return 2
    except RuleError as exc:
        logging.getLogger(__name__).error("Rule validation failed: %s", exc)
        return RULE_FAILURE
    targets = deduplicate([*plan.targets, *plan.system]) if args.run else plan.targets
    print_plan(plan, targets)
    PLAN_LOG.info("Selection: %.3fs", perf_counter() - started)
    if args.ci_plan:
        payload = {
            "head": head,
            "base": args.base,
            "action": "run" if plan.targets else "skip",
            "targets": plan.targets,
            "candidate_ut": plan.candidate,
            "collection_targets": plan.collection_targets,
            "changed_st": sorted(plan.system),
            "reasons": {target: sorted(reasons) for target, reasons in plan.reasons.items()},
            "fallback": plan.fallback,
            "rule_error": plan.rule_error,
            "check_rules": check_rules,
        }
        with tempfile.NamedTemporaryFile(mode="w", dir=args.ci_plan.parent, delete=False) as output:
            json.dump(payload, output, ensure_ascii=True)
        os.replace(output.name, args.ci_plan)
        return 0
    status = 0
    if args.ci_run and not plan.targets:
        return 77
    if (args.run or args.ci_run) and targets:
        pytest_started = perf_counter()
        status = subprocess.run(
            [sys.executable, *PYTEST, *pytest_options, "--", *targets], cwd=ROOT, check=False
        ).returncode
        PLAN_LOG.info(
            "pytest exit=%s, pytest=%.3fs, total=%.3fs",
            status,
            perf_counter() - pytest_started,
            perf_counter() - started,
        )
    return RULE_FAILURE if plan.rule_error else status


if __name__ == "__main__":
    PLAN_LOG.setLevel(logging.INFO)
    PLAN_LOG.addHandler(logging.StreamHandler(sys.stdout))
    PLAN_LOG.propagate = False
    sys.exit(main())
