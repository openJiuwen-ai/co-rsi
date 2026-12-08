"""Check local Markdown section references in developer instructions."""

import argparse
import hashlib
import logging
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


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("paths", nargs="*", type=Path)
    args = cli.parse_args()
    issues = diagnostics(ROOT, {p.resolve() for p in args.paths} or None)
    logging.basicConfig(stream=sys.stdout, format="%(message)s")
    for issue in issues:
        logging.error("%s", issue)
    raise SystemExit(bool(issues))
