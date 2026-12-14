"""DeepSData AgentKit checks tool proposals, records task handoffs and verifies tests."""

import argparse
import json
import os
from pathlib import Path
import sys
from .work import Task
from .bridge import Client, server
from .core import inspect_calls


def show(data):
    print(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


def read(path):
    return json.loads(Path(path).read_text("utf-8"))


def demo():
    request = {
        "messages": [{"role": "user", "content": "Review src/app.py"}],
        "tools": [{"type": "function", "function": {"name": k}} for k in ("read", "bash")],
    }
    calls = []
    for i in range(5):
        name, params = (
            ("bash", {"command": "cat src/app.py"}) if i % 2 else ("read", {"path": "src/app.py"})
        )
        call = {
            "id": "example" + str(i),
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(params)},
        }
        decision = inspect_calls(request, [call])
        calls.append({"turn": i + 1, "tool": name, "decision": decision.reason or "allow"})
        if decision.ok:
            request["messages"].extend(
                [
                    {"role": "assistant", "tool_calls": [call]},
                    {"role": "tool", "tool_call_id": call["id"], "content": "version 1"},
                ]
            )
    show(calls)


def main(argv=None):
    command = "agentkit" if Path(sys.argv[0]).stem == "agentkit" else "agent-run-checks"
    p = argparse.ArgumentParser(prog=command, description=__doc__)
    sub = p.add_subparsers(dest="op", required=True)
    sub.add_parser("demo", help="Simulate five calls locally")
    sub.add_parser("inspect", help="Check stdin JSON with request and calls")
    v = sub.add_parser("verify", help="Run trusted plan commands in an already isolated checkout")
    v.add_argument("--timeout", type=int, default=120, help="Seconds per operator-approved command")
    v.add_argument("--completed", action="append", default=None)
    v.add_argument("--pending", action="append", default=None)
    h = sub.add_parser("resume", help="Check the revision and print handoff information")
    s = sub.add_parser("serve", help="Bridge one run to a Chat Completions provider")
    for cmd in (v, h, s):
        cmd.add_argument("--root", default=".")
        cmd.add_argument("--plan", required=cmd != s)
        cmd.add_argument("--receipt", required=cmd != s)
    s.add_argument("--base-url", required=True, help="Include /v1 when required by the upstream")
    s.add_argument("--model", required=True)
    s.add_argument("--port", type=int, default=18887)
    s.add_argument("--run", required=True, help="Distinct scope per project, user and conversation")
    s.add_argument("--checkpoint", help="Optional private hash-only checkpoint file")
    s.add_argument("--coach", choices=["zh", "en"], help="Opt in to project workflow prompts")
    s.add_argument("--allow-tool", action="append", help="Optional allowlist. Repeat once per tool")
    s.add_argument(
        "--reply-only",
        action="store_true",
        help="Remove function tools and deny any tool proposals",
    )
    s.add_argument(
        "--stop-repetition",
        action="store_true",
        help="Interrupt highly repetitive visible prose before a tool",
    )
    s.add_argument("--guard-turns", action="store_true",
                   help="Guard short Chinese follow-ups, English planning leaks and denied actions")
    s.add_argument("--protect-service", action="append", default=[],
                   help="Hold common lifecycle commands targeting this service name. Repeatable.")
    s.add_argument("--no-compact", action="store_true")
    s.add_argument("--no-retry", action="store_true")
    s.add_argument(
        "--fit-native", action="store_true", help="For the compatible local Qwen gateway only"
    )
    args = p.parse_args(argv)
    if args.op == "demo":
        demo()
        return 0
    if args.op == "inspect":
        data = json.load(sys.stdin)
        decision = inspect_calls(data["request"], data["calls"])
        show(dict(ok=decision.ok, reason=decision.reason))
        return 0 if decision.ok else 1
    if bool(args.plan) != bool(args.receipt):
        p.error("--plan and --receipt must be supplied together")
    task = Task(args.root, read(args.plan)) if args.plan else None
    if args.plan and Path(args.plan).resolve() == Path(args.receipt).resolve():
        p.error("Separate the plan and the evidence file")
    if args.op == "verify":
        notes = {}
        if Path(args.receipt).exists():
            notes = task.resume(args.receipt)["operator_notes"]
        env = {
            k: os.environ[k]
            for k in ("PATH", "LANG", "LC_ALL", "TMPDIR", "TEMP", "SystemRoot")
            if k in os.environ
        }
        receipts = task.verify(env=env, timeout=args.timeout)
        report = task.checkpoint(
            args.receipt,
            receipts=receipts,
            completed=notes.get("completed", []) if args.completed is None else args.completed,
            pending=notes.get("pending", []) if args.pending is None else args.pending,
        )
        show(report)
        return {"passed": 0, "failed": 1, "unknown": 2}[report["status"]]
    if args.op == "resume":
        show(task.resume(args.receipt))
        return 0
    local = os.environ.get("ARC_LOCAL_TOKEN", "")
    if len(local) < 16:
        p.error("Set ARC_LOCAL_TOKEN to a private, random run token")
    if (
        args.checkpoint
        and args.receipt
        and Path(args.checkpoint).resolve()
        in (Path(args.receipt).resolve(), Path(args.plan).resolve())
    ):
        p.error("Use different paths for run checkpoints and task receipts")
    client = Client(
        args.base_url, os.environ.get("ARC_UPSTREAM_KEY", ""), fit_native=args.fit_native
    )
    with server(
        client=client,
        model=args.model,
        scope=args.run,
        port=args.port,
        token=local,
        checkpoint=args.checkpoint,
        coaching=bool(args.coach),
        language=args.coach,
        allow_tools=args.allow_tool,
        reply_only=args.reply_only,
        guard_turns=args.guard_turns,
        protect_services=args.protect_service,
        stop_repetition=args.stop_repetition,
        compact=not args.no_compact,
        retry=not args.no_retry,
        briefing=(lambda: task.briefing(args.receipt)) if task else None,
        emit=lambda event, data: print(
            json.dumps(dict(event=event, **data)), file=sys.stderr, flush=True
        ),
    ) as app:
        print("http://127.0.0.1:%d/v1" % app.server_port, flush=True)
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
