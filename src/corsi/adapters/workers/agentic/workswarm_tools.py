"""Bridge WorkSwarm's native per-run host tools to the owning stage socket."""

import argparse
import json
import subprocess
import sys
import uuid
from pathlib import Path

if __package__:
    from .tool_relay import exchange, write_json_line
else:
    from tool_relay import exchange, write_json_line


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("endpoint")
    parser.add_argument("stage_timeout", type=float)
    parser.add_argument("--_prompt-file", required=True, dest="prompt_file")
    parser.add_argument("--session")
    parser.add_argument("--cwd", required=True)
    parser.add_argument("--project-dir", required=True)
    parser.add_argument("--trusted-dir", action="append", default=[])
    parser.add_argument("--mode", default="code")
    parser.add_argument("--model")
    parser.add_argument("--timeout", type=float)
    args = parser.parse_args()
    tools = discover(args.endpoint)
    request_id = uuid.uuid4().hex
    envelope = dict(schema_version="0.1", request_id=request_id)
    frame = dict(
        envelope,
        type="run",
        input=Path(args.prompt_file).read_text(encoding="utf-8"),
        host_tools=tools,
        session_id=args.session,
        mode="agent.code.normal" if args.mode == "code" else args.mode,
        model=args.model,
        timeout_seconds=min(args.timeout or args.stage_timeout, args.stage_timeout),
        workspace=dict(cwd=args.cwd, project_dir=args.project_dir, trusted_dirs=args.trusted_dir),
    )
    command = [sys.executable, "-m", "jiuwenswarm.channels.process_cli.main", "--run-jsonl"]
    return relay(command, frame, args.endpoint)


def discover(endpoint):
    listing = exchange(endpoint, {"method": "tools/list"})
    return [
        dict(name=row["name"], description=row["description"], input_schema=row["inputSchema"])
        for row in listing["tools"]
    ]


def relay(command, frame, endpoint, *, keep_tool_events=False, event_stream=None):
    if event_stream is None:
        event_stream = sys.stdout
    envelope = {key: frame[key] for key in ("schema_version", "request_id")}
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8") as child:
        try:
            write_json_line(child.stdin, frame)
            for line in child.stdout:
                event = json.loads(line)
                tool_requested = event.get("event_type") == "host_tool.requested"
                if keep_tool_events or not tool_requested:
                    event_stream.write(line)
                    event_stream.flush()
                if not tool_requested:
                    continue
                call = event["payload"]
                result = exchange(
                    endpoint,
                    dict(
                        method="tools/call",
                        params={
                            "name": call["name"],
                            "arguments": call["arguments"],
                        },
                    ),
                )
                content = json.loads(result["content"][0]["text"]) if not result["isError"] else None
                response = dict(envelope, type="tool_result", session_id=event["session_id"], call_id=call["call_id"])
                if result["isError"]:
                    response["error"] = result["content"][0]["text"]
                else:
                    response["result"] = content
                write_json_line(child.stdin, response)
        finally:
            child.stdin.close()
    return child.returncode


if __name__ == "__main__":
    sys.exit(main())
