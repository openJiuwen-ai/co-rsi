#!/bin/sh
set -eu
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
exec "${python:-python3}" scripts/agent_lint/feedback.py
