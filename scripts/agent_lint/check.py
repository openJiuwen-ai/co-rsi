"""Check local Markdown section references in developer instructions."""

import argparse
import hashlib
import json
import logging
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
        if "#" not in body or "]" not in body:
            continue
        for line, href in extract(path, body, "links", document_links):
            url = urlsplit(href)
            if url.scheme or url.netloc or not url.fragment:
                continue
            dest = (path.parent / unquote(url.path)).resolve() if url.path else path
            if not dest.is_relative_to(root) or dest.suffix != ".md":
                continue
            if paths is not None and dest not in paths and path not in paths:
                continue
            if not dest.is_file() or unquote(url.fragment) not in headings(dest):
                issues.append(f"{path.relative_to(root)}:{line} DOC_LINK 章节引用失效：{unquote(href)}")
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
    issues = diagnostics(ROOT, {p.resolve() for p in args.paths} or None)
    issues.extend(example_diagnostics(ROOT))
    logging.basicConfig(stream=sys.stdout, format="%(message)s")
    for issue in issues:
        logging.error("%s", issue)
    raise SystemExit(bool(issues))
