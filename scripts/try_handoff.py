"""Run a reversible, offline regression drill on a disposable copy."""

import json
from pathlib import Path
import os
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent_run_checks import Task  # noqa: E402


def drill():
    source = ROOT / "examples"
    plan = json.loads((source / "plan.json").read_text(encoding="utf8"))
    for argv in plan["checks"].values():
        argv[0] = sys.executable
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "checkout"
        receipt = Path(tmp) / "receipt.json"
        shutil.copytree(source / "invoice", work)
        code = work / "invoice.py"
        original = code.read_text()
        code.write_text(original.replace("price * count", "price"))
        start = Task(work, plan)
        env = {"PATH": os.environ.get("PATH", "")}
        first = start.checkpoint(
            receipt, receipts=start.verify(env=env), pending=["Check quantities"]
        )
        code.write_text(original)
        second = Task(work, plan)
        stale = second.resume(receipt)["acceptance"]
        last = second.checkpoint(
            receipt, receipts=second.verify(env=env), completed=["Verified totals"]
        )
        return [first, stale, last]


if __name__ == "__main__":
    trace = drill()
    print(json.dumps(trace, indent=2))
    if [t["status"] for t in trace] != ["failed", "unknown", "passed"]:
        raise SystemExit("Unexpected verdicts")
