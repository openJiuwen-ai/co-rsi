# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run bounded coding actions against a scoped candidate workspace."""

import json
from difflib import unified_diff

from corsi.orchestration.worker_capability import invoke_worker

WORKSPACE_PROTOCOL = """
Return one JSON object per turn. Use {"actions":[...],"note":"brief plan or progress"}
or {"manifest":{...}} when your edits are complete. If both are present, actions
must succeed before the manifest is considered. Do not wrap JSON in Markdown.
At most four actions per turn. The next request shows only this turn's results,
your brief note and changed paths. Use the exact paths in the inventory.
Search or read targeted lines, then patch promptly. Keep a short note of the
relevant file, line region and next step. Avoid repeating directory listings.
Use search for a function name rather than repeatedly reading the beginning of a file.
Use next_start to advance a read. Aim for one tractable change grounded in the evidence.
Save the last round for the manifest.
Actions:
- {"op":"list","prefix":"optional directory or path prefix","offset":0}
- {"op":"search","query":"literal text","prefix":"optional path prefix"}
- {"op":"read","path":"file","start":1,"lines":30}
- {"op":"patch","path":"file","old":"unique exact text","new":"replacement"}
- {"op":"diff","path":"changed file"}
- {"op":"create","path":"new file","text":"initial contents"}
- {"op":"delete","path":"file"}
Use the manifest schema below for the manifest object.
"""


class WorkspaceEditor:
    """Stage edits privately until the caller accepts the final manifest."""

    def __init__(self, candidate):
        self.candidate = candidate
        self.initial = set(candidate.list_paths())
        self.pending = {}

    def paths(self):
        return sorted(
            (self.initial | self.pending.keys()) - {name for name, content in self.pending.items() if content is None}
        )

    def read(self, path):
        if self.candidate.access(path) not in ("editable", "readonly"):
            raise ValueError("File is not visible in the workspace")
        if path in self.pending:
            content = self.pending[path]
        else:
            content = self.candidate.read_bytes(path) if path in self.initial else None
        if content is None:
            raise ValueError("File is not visible in the workspace")
        return content.decode("utf-8")

    def act(self, action):
        op = action["op"]
        if op in ("list", "search"):
            prefix = action.get("prefix", "")
            if not isinstance(prefix, str):
                raise ValueError("prefix must be text")
            paths = [path for path in self.paths() if path.startswith(prefix)]
            if op == "list":
                offset = action.get("offset", 0)
                if type(offset) is not int or offset < 0:
                    raise ValueError("offset must be a nonnegative integer")
                page_end = offset + 24
                return dict(paths=paths[offset:page_end], total=len(paths))
            query = action["query"]
            if not isinstance(query, str) or not 1 <= len(query) <= 120:
                raise ValueError("query must have 1 to 120 characters")
            matches = []
            for path in paths:
                try:
                    body = self.read(path)
                except UnicodeDecodeError:
                    continue
                for number, line in enumerate(body.splitlines(), 1):
                    position = line.find(query)
                    if position >= 0:
                        excerpt_start = max(0, position - 40)
                        excerpt_end = position + 140
                        matches.append([path, number, line[excerpt_start:excerpt_end]])
                    if len(matches) == 12:
                        return dict(matches=matches, limited=True)
            return dict(matches=matches, limited=False)

        path = action["path"]
        if not isinstance(path, str):
            raise ValueError("path must be text")
        if op == "read":
            start, lines = action.get("start", 1), action.get("lines", 30)
            if any(type(value) is not int or value < 1 for value in (start, lines)):
                raise ValueError("read requires positive start and lines")
            body = self.read(path).splitlines()
            excerpt, size = [], 0
            start_index = start - 1
            end_index = start_index + min(lines, 40)
            for n, line in enumerate(body[start_index:end_index], start):
                rendered = f"{n}: {line[:240]}"
                if size + len(rendered) + 1 > 2400:
                    break
                excerpt.append(rendered)
                size += len(rendered) + 1
            next_start = start + len(excerpt)
            return dict(
                path=path,
                total_lines=len(body),
                excerpt="\n".join(excerpt),
                next_start=next_start if next_start <= len(body) else None,
            )
        if self.candidate.access(path) != "editable":
            raise ValueError("File is outside the editable workspace")
        if op == "diff":
            if path not in self.pending:
                return dict(path=path, diff="")
            original = self.candidate.read_bytes(path) if path in self.initial else b""
            revised = self.pending[path] or b""
            lines = unified_diff(original.decode().splitlines(), revised.decode().splitlines(), n=2)
            excerpt = []
            for line in lines:
                excerpt.append(line[:240])
                if len(excerpt) == 24:
                    break
            return dict(path=path, diff="\n".join(excerpt)[:2000])
        if op == "delete":
            self.read(path)
            self.pending[path] = None
        elif op == "create":
            text = action["text"]
            if path in self.paths() or not isinstance(text, str) or len(text) > 4000:
                raise ValueError("create requires a new path and at most 4000 characters")
            self.pending[path] = text.encode("utf-8")
        elif op == "patch":
            old, new = action["old"], action["new"]
            valid_text = isinstance(old, str) and isinstance(new, str)
            if not valid_text or not old or max(len(old), len(new)) > 4000:
                raise ValueError("patch requires nonempty old text and at most 4000 characters per field")
            body = self.read(path)
            # Match line endings shown by read without rewriting the rest of the file.
            without_crlf = body.replace("\r\n", "")
            if without_crlf != body and "\n" not in without_crlf and "\r" not in without_crlf:
                old = old.replace("\r\n", "\n").replace("\n", "\r\n")
                new = new.replace("\r\n", "\n").replace("\n", "\r\n")
            elif "\r" not in body and "\n" in body:
                old = old.replace("\r\n", "\n")
                new = new.replace("\r\n", "\n")
            start = body.find(old)
            if start < 0 or body.find(old, start + 1) >= 0:
                raise ValueError("old text must match exactly once")
            self.pending[path] = body.replace(old, new, 1).encode("utf-8")
        else:
            raise ValueError("Unknown workspace action")
        return dict(path=path, operation=op)

    def changes(self):
        return {
            path: content
            for path, content in self.pending.items()
            if content != (self.candidate.read_bytes(path) if path in self.initial else None)
        }


def edit_workspace(candidate, ctx, prompt, max_rounds):
    editor = WorkspaceEditor(candidate)
    state = {}
    reads = {}
    for index in range(max_rounds):
        remaining = max_rounds - index - 1
        step = json.dumps(
            dict(
                round=index + 1,
                remaining=remaining,
                inventory=editor.paths()[:24],
                read_progress=reads,
                next_step="Return the final manifest now."
                if not remaining
                else "Inspect only what your next patch needs.",
                **state,
            ),
            ensure_ascii=False,
        )
        output, _ = invoke_worker(
            ctx,
            f"ahe-workspace-round-{index}",
            operation="workspace_turn",
            instruction=prompt + "\n\nWorkspace state:\n" + step,
            require_native=True,
            omit_files=True,
        )
        try:
            reply = json.loads(output)
            if not isinstance(reply, dict):
                raise ValueError("Expected a JSON object")
            manifest = reply.get("manifest")
            if isinstance(manifest, dict) and "actions" not in reply:
                return json.dumps(manifest, ensure_ascii=False), editor.changes()
            actions = reply["actions"]
            if not isinstance(actions, list) or not 1 <= len(actions) <= 4:
                raise ValueError("Expected one to four workspace actions")
            results = []
            action_failed = False
            for action in actions:
                try:
                    result = editor.act(action)
                    if action["op"] == "read":
                        path = action["path"]
                        if path in reads or len(reads) < 12:
                            reads[path] = result["next_start"]
                except (ValueError, TypeError, KeyError) as exc:
                    result = dict(error=str(exc)[:240])
                    action_failed = True
                results.append(json.dumps(result, ensure_ascii=False)[:2700])
            if isinstance(manifest, dict) and not action_failed:
                return json.dumps(manifest, ensure_ascii=False), editor.changes()
            state = dict(
                note=str(reply.get("note") or state.get("note", ""))[:600],
                changed_paths=sorted(editor.changes()),
                results=results,
            )
        except (ValueError, TypeError, KeyError):
            # Each Worker call starts with only this state. Keep the last usable
            # tool results so a malformed reply does not discard its source excerpt.
            state.update(error="Return valid JSON with actions or a manifest.", changed_paths=sorted(editor.changes()))
    return "", {}
