#!/bin/sh
# Ignore ordinary edits before starting Python. Shell writes are covered at Stop.
set -eu
event=$(cat)
case $event in
    *Stop*|*.md*|*ut_selection.json*) ;;
    *) exit 0 ;;
esac
# A tool response or the text being edited may mention Markdown even for a code edit.
# Use only the event kind and edit destinations for the fast-path decision.
if [ "${1:-}" != stop ] && command -v jq >/dev/null 2>&1; then
    if ! printf '%s' "$event" | jq -e '
        .hook_event_name == "Stop" or
        ((.tool_input.file_path // "") | endswith(".md") or endswith("scripts/ut_selection.json")) or
        ((.tool_input.command // "") | split("\n") | any(test("^[*]{3} (Update File|Add File|Delete File|Move to): ") and (endswith(".md") or endswith("scripts/ut_selection.json"))))
    ' >/dev/null; then exit 0; fi
fi
root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"
python=${VIRTUAL_ENV:+$VIRTUAL_ENV/bin/python}
if [ -x .venv/bin/python ]; then
    python=.venv/bin/python
elif [ ! -x "${python:-}" ]; then
    common=$(git rev-parse --path-format=absolute --git-common-dir)
    shared=$(dirname "$common")/.venv/bin/python
    if [ -x "$shared" ]; then python=$shared; fi
fi
printf '%s' "$event" | "${python:-python3}" scripts/agent_lint/feedback.py
