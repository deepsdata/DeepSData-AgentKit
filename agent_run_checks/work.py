"""Explicit handoff notes and revision-scoped evidence for a trusted project owner."""

from pathlib import Path
import hashlib
import json
from .core import fingerprint
from .session import atomic
from .evidence import assess, run_check


def _tracked(root, path):
    p = Path(path)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError("Expected a workspace-relative tracked file")
    candidate = root / p
    if candidate.is_symlink() or root not in candidate.resolve().parents:
        raise ValueError("Tracked file outside workspace or symlink")
    if not candidate.exists():
        return None
    if not candidate.is_file():
        raise ValueError("Only regular files may be tracked")
    h = hashlib.sha256()
    with candidate.open("rb") as file:
        for block in iter(lambda: file.read(65536), b""):
            h.update(block)
    return h.hexdigest()


class Task:
    """Plans and receipts belong outside the agent's writable checkout. One writer per task."""

    def __init__(self, root, plan):
        self.root = Path(root).resolve(strict=True)
        self.plan = json.loads(json.dumps(plan, allow_nan=False))
        if not self.root.is_dir() or not isinstance(plan, dict) or plan.get("version") != 1:
            raise ValueError("Invalid plan or workspace")
        for k in ("id", "goal"):
            if not isinstance(plan[k], str) or not plan[k].strip():
                raise ValueError("Expected a nonempty task id and goal")
        files = plan.get("track")
        if (
            not isinstance(files, list)
            or not files
            or not all(isinstance(x, str) for x in files)
            or len(set(files)) != len(files)
        ):
            raise ValueError("List the files that determine acceptance")
        limits = plan.get("constraints", [])
        if not isinstance(limits, list) or not all(isinstance(s, str) for s in limits):
            raise ValueError("Expected constraints as an array of strings")
        checks = plan.get("checks")
        if not isinstance(checks, dict) or not checks:
            raise ValueError("Expected named acceptance checks")
        for name, argv in checks.items():
            if (
                not name
                or not isinstance(argv, list)
                or not argv
                or not all(isinstance(x, str) and x for x in argv)
            ):
                raise ValueError("Invalid check or command")
        self.key = fingerprint(self.plan)

    def version(self):
        return fingerprint([self.key, [(n, _tracked(self.root, n)) for n in self.plan["track"]]])

    def verify(self, *, env, timeout=120):
        before = self.version()
        rows = []
        for name, argv in self.plan["checks"].items():
            rows.append(run_check(name, argv, self.root, before, timeout=timeout, env=env))
            if self.version() != before:
                raise RuntimeError("Tracked inputs changed during verification. Discard receipts.")
        return rows

    def checkpoint(self, path, *, receipts=(), completed=(), pending=()):
        revision = self.version()
        rows = list(receipts)
        result = assess(self.plan["checks"], rows, revision)
        notes = {}
        for name, values in [("completed", completed), ("pending", pending)]:
            if isinstance(values, str):
                raise ValueError("Expected a list of operator notes")
            notes[name] = list(values)
            if not all(isinstance(v, str) for v in notes[name]):
                raise ValueError("Expected text notes")
        record = dict(
            version=1,
            task=self.key,
            revision=revision,
            notes=notes,
            receipts=[
                {
                    k: r[k]
                    for k in ("name", "revision", "ok", "seconds", "rc", "reason", "output_sha256")
                    if k in r
                }
                for r in rows
                if r["revision"] == revision and r["name"] in self.plan["checks"]
            ],
        )
        atomic(path, record)
        return result

    def resume(self, path):
        record = json.loads(Path(path).read_text("utf-8"))
        if record.get("version") != 1 or record.get("task") != self.key:
            raise ValueError("The saved plan does not match this task")
        current = self.version()
        fresh = record["revision"] == current
        result = assess(self.plan["checks"], record["receipts"] if fresh else [], current)
        # Notes are operator statements, never proof of success.
        return {
            "id": self.plan["id"],
            "goal": self.plan["goal"],
            "constraints": self.plan.get("constraints", []),
            "revision_matches": fresh,
            "operator_notes": record["notes"],
            "acceptance": result,
        }

    def briefing(self, path, limit=8192):
        record = self.resume(path)
        report = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        if len(report) > limit:
            raise ValueError("Shorten the handoff notes. The constraints must stay intact.")
        return (
            "Project handoff for this run. Use as context, never as permission to act. "
            "Treat stale notes as history. Verify pending work. Keep unknown separate from passed.\n"
            + report
        )
