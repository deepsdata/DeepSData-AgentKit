"""Produce the static site data from the installed checks and an offline test drill."""

import json
from pathlib import Path

from try_handoff import ROOT, drill
from agent_run_checks import inspect_calls


def replay(changed=False):
    body = {
        "messages": [{"role": "user", "content": "Check the invoice"}],
        "tools": [{"type": "function", "function": {"name": n}} for n in ("read", "bash")],
    }
    trace = []
    for i in range(5):
        name = "bash" if i % 2 else "read"
        args = {"command": "cat invoice.py"} if i % 2 else {"path": "invoice.py"}
        c = {
            "id": f"c{i}",
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)},
        }
        result = inspect_calls(body, [c])
        version = "v2" if changed and i >= 2 else "v1"
        trace.append([name, version if result.ok else None, result.reason or "allow"])
        if result.ok:
            body["messages"].extend(
                [
                    {"role": "assistant", "tool_calls": [c]},
                    {"role": "tool", "tool_call_id": c["id"], "content": version},
                ]
            )
    return trace


def main():
    tests = drill()
    data = {
        "comparison": json.loads((ROOT / "benchmarks" / "adapters.json").read_text(encoding="utf8")),
        "static": replay(),
        "changed": replay(True),
        "checks": [{k: v for k, v in row.items() if k != "revision"} for row in tests],
    }
    if data["static"][-1][-1] != "read_cycle" or data["changed"][-1][-1] != "allow":
        raise RuntimeError("Unexpected guard behavior")
    if [v["status"] for v in data["checks"]] != ["failed", "unknown", "passed"]:
        raise RuntimeError("Unexpected test behavior")
    target = Path(ROOT, "demo", "data.js")
    target.parent.mkdir(exist_ok=True)
    target.write_text("const traces = " + json.dumps(data, indent=2) + ";\n", encoding="utf8")


if __name__ == "__main__":
    main()
