#!/bin/sh
set -eu
if [ "${1:-}" = "--corsi-agent-probe" ]; then
    exec /opt/rsi-agents/bin/python -c '
import os,json
try:
    with open("/proc/1/environ","rb") as f: f.read(1)
    readable=True
except PermissionError:
    readable=False
print(json.dumps(dict(uid=os.geteuid(), grading_secret_present="CORSI_CANNBENCH_PASSWORD" in os.environ, platform_env_readable=readable)))
'
fi
if [ "${1:-}" = "--corsi-collect-project" ]; then
    exec /opt/rsi-agents/bin/python -c 'import shutil,sys; shutil.copytree(sys.argv[1],sys.argv[2],symlinks=True)' "$2" "$3"
fi
exec /opt/rsi-agents/bin/jiuwenswarm-process "$@"
