"""Check local Markdown section references in developer instructions."""

import argparse
import ast
import hashlib
import json
import logging
import re
import runpy
import shutil
import subprocess
import sys
import unicodedata
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
SOURCES = (
    "AGENTS.md",
    "CLAUDE.md",
    "src/corsi/agents/AGENTS.md",
    "src/corsi/agents/CLAUDE.md",
    ".agents/skills",
    ".agents/agent-docs",
)
REF_PREFIXES = (
    "src/corsi/",
    "adapters/",
    "library/",
    "config/",
    "examples/",
    "scripts/",
    "docs/",
    "tests/",
    ".agents/agent-docs/",
)
SPEC_FILE_RE = re.compile(r"^S[-_]\d+[-_][A-Za-z0-9_-]+\.md$")
MODULE_SYMBOL_RE = re.compile(r"^(corsi\.[a-zA-Z0-9_.]+):([A-Za-z_][A-Za-z0-9_]*)$")
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
PLAIN_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_./(\"-])((?:src/corsi|adapters|library|config|examples|scripts|docs|tests|\.agents/agent-docs)"
    r"/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.(?:py|md|yaml|yml|json|sh))"
)


def source(root, path):
    name = path.relative_to(root).as_posix()
    return name in SOURCES or (name.startswith((".agents/skills/", ".agents/agent-docs/")) and path.suffix == ".md")


@cache
def git_executable():
    executable = shutil.which("git")
    if executable is None:
        raise FileNotFoundError("git executable not found")
    return str(Path(executable).absolute())


def git_paths(root, *args):
    output = subprocess.check_output([git_executable(), "-C", root, args[0], "-z", *args[1:]])
    return {root / name.decode() for name in output.split(b"\0") if name}


def changed(root, *pathspecs):
    # One read includes staged, unstaged, and untracked paths. Treat renames as
    # deletion + addition so incoming references to the old name are checked.
    records = subprocess.check_output(
        [
            git_executable(),
            "-C",
            root,
            "status",
            "--porcelain=v1",
            "-z",
            "--no-renames",
            "--untracked-files=all",
            "--",
            *(pathspecs or ("*.md",)),
        ]
    )
    return {root / record[3:].decode() for record in records.split(b"\0") if record}


class AnchorIds(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id" or (tag == "a" and name == "name"):
                self.ids.add(value)


def heading_ids(tokens):
    html = AnchorIds()
    ids = set()
    for i, token in enumerate(tokens):
        for item in token.children or [token]:
            if item.type in {"html_block", "html_inline"}:
                html.feed(item.content)
        if token.type != "heading_open":
            continue
        title = "".join(t.content for t in tokens[i + 1].children if t.type in {"text", "code_inline"})
        slug = "".join(c for c in title.lower() if c in "-_ " or unicodedata.category(c)[0] in "LMN").replace(" ", "-")
        anchor = slug
        n = 0
        while anchor in ids:
            n += 1
            anchor = f"{slug}-{n}"
        ids.add(anchor)
    return sorted(ids | html.ids)


def document_links(tokens):
    links = []
    for token in tokens:
        for child in token.children or ():
            if child.type == "link_open":
                links.append((token.map[0] + 1 if token.map else 1, child.attrGet("href")))
    return links


def diagnostics(root, paths=None, parsed=None):
    # Cache only pure parsing results. Always resolve links against the live tree.
    if parsed is None:
        parsed = {}

    @cache
    def parser():
        from markdown_it import MarkdownIt

        return MarkdownIt("commonmark").enable("table")

    def extract(path, body, field, build):
        key = str(path.relative_to(root))
        digest = hashlib.sha256(body.encode()).hexdigest()
        entry = parsed.get(key)
        if entry is None or entry["digest"] != digest:
            entry = parsed[key] = {"digest": digest}
        if field not in entry:
            entry[field] = build(parser().parse(body))
        return entry[field]

    @cache
    def headings(path):
        return extract(path, path.read_text(), "headings", heading_ids)

    names = {p.name for p in paths} if paths is not None else set()
    issues = []
    files = git_paths(root, "ls-files", "--cached", "--others", "--exclude-standard", "--", *SOURCES)
    for path in sorted(files):
        if not source(root, path) or not path.is_file() or path.is_symlink():
            continue
        body = path.read_text()
        if paths is not None and path not in paths:
            if "%" not in body and not any(name in body for name in names):
                continue
        if "#" not in body and "]" not in body:
            continue
        for line, href in extract(path, body, "links", document_links):
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            if not url.path and not url.fragment:
                continue
            dest = (path.parent / unquote(url.path)).resolve() if url.path else path
            if not dest.is_relative_to(root):
                continue
            if paths is not None and dest not in paths and path not in paths:
                continue
            if not dest.exists():
                issues.append(f"{path.relative_to(root)}:{line} DOC_LINK 本地引用不存在：{unquote(href)}")
            elif url.fragment and dest.suffix.lower() == ".md":
                if unquote(url.fragment) not in headings(dest):
                    issues.append(f"{path.relative_to(root)}:{line} DOC_LINK 章节引用失效：{unquote(href)}")
    return issues


def _instruction_files(root, paths=None):
    files = git_paths(root, "ls-files", "--cached", "--", "AGENTS.md", "src/corsi/agents/AGENTS.md", ".agents/skills")
    if paths is not None:
        for path in paths:
            if source(root, path) and not path.relative_to(root).as_posix().startswith(".agents/agent-docs/"):
                files.add(path)
    return sorted(p for p in files if p.suffix == ".md" and p.is_file() and not p.is_symlink())


def _resolve_module_file(root, module_name):
    parts = module_name.split(".")
    py_file = root / "src" / Path(*parts[:-1], parts[-1] + ".py")
    if py_file.is_file():
        return py_file
    pkg_init = root / "src" / Path(*parts, "__init__.py")
    return pkg_init if pkg_init.is_file() else None


def _check_inline_ref(root, rel, line_no, token):
    if any(ch in token for ch in "<>*?{} \t") or token.endswith("/"):
        return None
    if token.startswith(REF_PREFIXES) or SPEC_FILE_RE.match(token):
        candidates = [root / token]
        if SPEC_FILE_RE.match(token):
            candidates.append(root / ".agents/agent-docs/specs" / token)
        if not any(cand.exists() for cand in candidates):
            return f"{rel}:{line_no} DOC_REF 引用路径不存在：{token}"
        return None
    matched = MODULE_SYMBOL_RE.match(token)
    if matched:
        mod, sym = matched.groups()
        module_file = _resolve_module_file(root, mod)
        if module_file is None:
            return f"{rel}:{line_no} DOC_REF 模块引用不存在：{token}"
        if sym not in module_file.read_text(encoding="utf-8"):
            if root != ROOT:
                return f"{rel}:{line_no} DOC_REF 模块引用不存在：{token}"
            import importlib

            if not hasattr(importlib.import_module(mod), sym):
                return f"{rel}:{line_no} DOC_REF 模块引用不存在：{token}"
    return None


def reference_diagnostics(root, paths=None):
    issues = []
    for path in _instruction_files(root, paths):
        rel = path.relative_to(root)
        in_fence = False
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for match in INLINE_CODE_RE.finditer(line):
                issue = _check_inline_ref(root, rel, line_no, match.group(1).strip())
                if issue:
                    issues.append(issue)
            for match in PLAIN_PATH_RE.finditer(line):
                tok = match.group(1)
                if not (root / tok).exists() and not (path.parent / tok).exists():
                    issues.append(f"{rel}:{line_no} DOC_REF 引用路径不存在：{tok}")
    return issues


def instruction_diagnostics(root):
    import yaml

    issues = []
    for rel in ("CLAUDE.md", "src/corsi/agents/CLAUDE.md"):
        importer = root / rel
        if importer.is_file() and importer.read_text(encoding="utf-8").strip() != "@AGENTS.md":
            issues.append(f"{rel} CLAUDE_IMPORT 入口文件须仅包含 @AGENTS.md")
    skills = git_paths(root, "ls-files", "--cached", "--", ".agents/skills/*/SKILL.md")
    for path in sorted(skills):
        if not path.is_file() or path.is_symlink():
            continue
        text = path.read_text(encoding="utf-8")
        parts = text.split("---", 2)
        meta = yaml.safe_load(parts[1]) if text.startswith("---") and len(parts) >= 3 else None
        rel = path.relative_to(root)
        if not isinstance(meta, dict) or meta.get("name") != path.parent.name:
            issues.append(f"{rel} SKILL_META name 须与目录名 {path.parent.name} 一致")
        elif not str(meta.get("description") or "").strip():
            issues.append(f"{rel} SKILL_META 缺少 description")
    return issues


LAYER_FORBIDDEN = {
    "contracts": ("corsi.substrate", "corsi.kernel", "corsi.orchestration", "corsi.run", "corsi.views"),
    "substrate": ("corsi.kernel", "corsi.orchestration", "corsi.run", "corsi.views"),
    "kernel": ("corsi.run", "corsi.views"),
}
LAYER_ALLOWLIST = {
    ("src/corsi/substrate/sandbox/process.py", "corsi.kernel.execution.supervisor"),
    ("src/corsi/substrate/reporting.py", "corsi.views"),
    ("src/corsi/kernel/assembly.py", "corsi.run.run_format"),
    ("src/corsi/kernel/assembly.py", "corsi.run.broker_environment"),
}


def _imported_targets(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.lineno, node.module
            for alias in node.names:
                if alias.name != "*":
                    yield node.lineno, f"{node.module}.{alias.name}"


def _is_allowlisted(rel, target):
    for allowed_rel, prefix in LAYER_ALLOWLIST:
        if rel == allowed_rel and (target == prefix or target.startswith(prefix + ".")):
            return True
    return False


def layer_diagnostics(root):
    corsi_root = root / "src" / "corsi"
    if not corsi_root.is_dir():
        return []
    issues = []
    for layer, forbidden in LAYER_FORBIDDEN.items():
        layer_dir = corsi_root / layer
        if not layer_dir.is_dir():
            continue
        for path in sorted(layer_dir.rglob("*.py")):
            if "__pycache__" in path.parts or not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
            except SyntaxError:
                continue
            reported = set()
            for lineno, target in _imported_targets(tree):
                if any(target == p or target.startswith(p + ".") for p in forbidden) and not _is_allowlisted(
                    rel, target
                ):
                    key = (lineno, target)
                    if key not in reported:
                        reported.add(key)
                        issues.append(f"{rel}:{lineno} LAYER_BOUNDARY {layer} 层禁止反向引用 {target}")
    return issues


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复的登记名：{key}")
        result[key] = value
    return result


def example_diagnostics(root):
    import yaml
    from markdown_it import MarkdownIt

    parser = MarkdownIt("commonmark").enable("table")
    examples = root / "examples"
    catalog = root / "config/official_cases.json"
    tracked = git_paths(root, "ls-files", "--cached", "--", "examples")
    if not tracked and not examples.exists() and not catalog.exists():
        return []
    issues = []
    dirs = {path.relative_to(examples).parts[0] for path in tracked
            if len(path.relative_to(examples).parts) > 1}
    for name in sorted(dirs):
        if not (examples / name / "README.md").is_file():
            issues.append(f"examples/{name}/README.md EXAMPLE_README 缺少案例说明")

    index = examples / "README.md"
    if not index.is_file():
        issues.append("examples/README.md EXAMPLE_INDEX 缺少案例索引")
    else:
        for line, href in document_links(parser.parse(index.read_text())):
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            target = (examples / unquote(url.path)).resolve() if url.path else index
            valid = target.is_relative_to(root) and target.exists()
            if valid and url.fragment and target.suffix.lower() == ".md":
                valid = unquote(url.fragment) in heading_ids(parser.parse(target.read_text()))
            if not valid:
                issues.append(f"examples/README.md:{line} EXAMPLE_INDEX 无效链接：{href}")

    try:
        entries = json.loads(catalog.read_text(), object_pairs_hook=unique_keys)
        if not isinstance(entries, dict):
            raise ValueError("需要 JSON 对象")
        for section in ("configurations", "artifacts"):
            mapping = entries.get(section)
            if not isinstance(mapping, dict):
                raise ValueError(f"{section} 需要名称到路径的映射")
            for name, filename in mapping.items():
                try:
                    if not isinstance(filename, str) or Path(filename).is_absolute():
                        raise ValueError("需要仓内相对路径")
                    path = (root / filename).resolve()
                    if not path.is_relative_to(root) or path.suffix.lower() not in (".yml", ".yaml"):
                        raise ValueError("需要仓内 YAML 文件")
                    doc = yaml.safe_load(path.read_text())
                    if not isinstance(doc, dict):
                        raise ValueError("需要 YAML 映射")
                    if section == "artifacts":
                        if "runner" in doc:
                            runner_module = root / "apps/rsi_lab/tools/rsi_lab_cannbench.py"
                            runner = runpy.run_path(str(runner_module))["RUNNER"]
                            if doc["runner"] != runner:
                                raise ValueError(f"未知 runner：{doc['runner']}")
                        else:
                            recipe = (path.parent / doc.get("recipe", "recipe.yaml")).resolve()
                            if (not recipe.is_relative_to(path.parent) or not recipe.is_file()
                                    or recipe.suffix not in (".yaml", ".yml")):
                                raise ValueError(f"无法定位模板配方：{recipe}")
                except (OSError, ValueError, TypeError, yaml.YAMLError) as exc:
                    issues.append(f"config/official_cases.json EXAMPLE_CONFIG {section}.{name} → {filename}：{exc}")
    except (OSError, ValueError) as exc:
        issues.append(f"config/official_cases.json EXAMPLE_CONFIG {exc}")
    return issues


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("paths", nargs="*", type=Path)
    args = cli.parse_args()
    target_paths = {p.resolve() for p in args.paths} or None
    issues = diagnostics(ROOT, target_paths)
    issues.extend(reference_diagnostics(ROOT, target_paths))
    issues.extend(instruction_diagnostics(ROOT))
    issues.extend(example_diagnostics(ROOT))
    issues.extend(layer_diagnostics(ROOT))
    logging.basicConfig(stream=sys.stdout, format="%(message)s")
    for issue in issues:
        logging.error("%s", issue)
    raise SystemExit(bool(issues))
