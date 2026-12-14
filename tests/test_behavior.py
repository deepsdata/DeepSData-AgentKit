import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from agent_run_checks import Run, Task, assess, correction, inspect_calls, run_check
from agent_run_checks.core import ALIASES, static_search


def tool(name, args):
    return {
        "id": "local",
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args)},
    }


def query(values):
    request = {
        "messages": [{"role": "user", "content": "Check the failing code"}],
        "tools": [{"type": "function", "function": {"name": n}} for n in ("terminal", "read_file")],
    }
    call = tool("terminal", {"command": "cd ./src && grep -n 'cost|quantity' app.py"})
    for i, value in enumerate(values):
        step = dict(call, id="s" + str(i))
        request["messages"].extend(
            [
                {"role": "assistant", "tool_calls": [step]},
                {"role": "tool", "tool_call_id": step["id"], "content": value},
            ]
        )
    return request, call


def notice(n, ref="prior"):
    # Synthetic envelope. No commands are executed.
    return (
        f"[hermes note: this result is byte-identical to the terminal result earlier this turn "
        f"(tool_call_id {ref}). Refer to that result; it has not changed. Args: grep…]\n\n"
        f"[hermes note: this is the {n}th consecutive identical call to terminal with identical "
        f"arguments returning the same result. Choose a different approach.]"
    )


class Repeats(unittest.TestCase):
    def test_changed_ordinals_do_not_reset_loop(self):
        b, c = query([notice(i) for i in range(8, 11)])
        original = copy.deepcopy(b)
        v = inspect_calls(b, [c])
        self.assertEqual(v.reason, "search_cycle")
        retry = correction(b, v)
        self.assertFalse(inspect_calls(retry, [c]).ok)
        self.assertEqual([t["function"]["name"] for t in retry["tools"]], ["read_file"])
        self.assertEqual(original, b)

    def test_changed_receipt_reference_matters(self):
        b, c = query([notice(i, str(i)) for i in range(4, 7)])
        self.assertTrue(inspect_calls(b, [c]).ok)

    def test_runtime_numbers_must_survive(self):
        b, c = query(["item 4", "item 5", "item 6"])
        self.assertTrue(inspect_calls(b, [c]).ok)
        b, c = query([notice(4), notice(5), notice(6) + "\nnew output"])
        self.assertTrue(inspect_calls(b, [c]).ok)

    def test_explicit_repeats_and_mutation(self):
        b, c = query(["A"] * 3)
        self.assertFalse(inspect_calls(b, [c]).ok)
        self.assertTrue(inspect_calls(b, [c], allow_repeats=True).ok)
        b["messages"][0]["content"] = "请持续观察"
        self.assertTrue(inspect_calls(b, [c]).ok)
        b["messages"][0]["content"] = "Check"
        b["messages"].extend(
            [
                dict(role="assistant", tool_calls=[tool("patch", {"path": "b"})]),
                dict(role="tool", tool_call_id="local", content="done"),
            ]
        )
        self.assertTrue(inspect_calls(b, [c]).ok)

    def test_composite_shell_is_not_a_static_read(self):
        for cmd in (
            "date",
            "tail -f a.log",
            "grep x y > evidence",
            "rg a | sh",
            "echo grep",
            "grep a; echo b",
            "grep a && echo b",
        ):
            self.assertFalse(static_search("terminal", dict(command=cmd), ALIASES))

    def test_expanding_pages(self):
        history = {
            "messages": [{"role": "user", "content": "Inspect the module"}],
            "tools": [{"type": "function", "function": {"name": "read"}}],
        }

        def page(offset, size):
            return tool("read", {"path": "app.py", "offset": offset, "limit": size})

        for n in (50, 60, 80, 100):
            history["messages"].extend(
                [
                    {"role": "assistant", "tool_calls": [page(42, n)]},
                    {
                        "role": "tool",
                        "tool_call_id": "local",
                        "content": "".join(f"n = {i}\n" for i in range(n)),
                    },
                ]
            )
        self.assertEqual(inspect_calls(history, [page(42, 120)]).reason, "overlapping_pages")
        self.assertTrue(inspect_calls(history, [page(142, 120)]).ok)
        self.assertTrue(inspect_calls(history, [page(42, 280)]).ok)
        history["messages"][-1]["content"] = "updated\n" + history["messages"][-1]["content"]
        self.assertTrue(inspect_calls(history, [page(42, 120)]).ok)

    def test_client_alias_mapping(self):
        b, c = query(["A"] * 3)
        for m in b["messages"]:
            for t in m.get("tool_calls", []):
                t["function"]["name"] = "shell_exec"
        c["function"]["name"] = "shell_exec"
        b["tools"][0]["function"]["name"] = "shell_exec"
        self.assertFalse(Run("agent-c", aliases={"shell_exec": "shell"}).inspect(b, [c]).ok)


class Evidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.p = Path(temp.name)
        self.record = self.p / "state.json"
        self.root = self.p / "checkout"
        self.root.mkdir()
        self.file = self.root / "entry.py"
        self.file.write_text("print('work-product-sentinel')\n")
        self.plan = {
            "id": "job",
            "version": 1,
            "goal": "repair",
            "constraints": ["local only"],
            "track": ["entry.py"],
            "checks": {"smoke": [sys.executable, "-I", "-B", "entry.py"]},
        }
        self.t = Task(self.root, self.plan)

    def verify(self):
        rows = self.t.verify(env={"PATH": os.environ.get("PATH", "")}, timeout=10)
        return self.t.checkpoint(
            self.record, receipts=rows, completed=["examined"], pending=["review"]
        )

    def test_revision_change_invalidates_pass(self):
        self.assertEqual(self.verify()["status"], "passed")
        self.assertNotIn("work-product-sentinel", self.record.read_text())
        self.file.write_text("print('different')\n")
        state = self.t.resume(self.record)
        self.assertFalse(state["revision_matches"])
        self.assertEqual(state["acceptance"]["status"], "unknown")

    def test_compatible_cross_client_resume(self):
        self.verify()
        other = Task(self.root, copy.deepcopy(self.plan))
        note = other.briefing(self.record)
        for k in ("repair", "review", "examined", "local only", "passed"):
            self.assertIn(k, note)
        with self.assertRaises(ValueError):
            other.briefing(self.record, limit=1)

    def test_stale_plan_is_not_resumed(self):
        self.verify()
        updated = dict(self.plan, goal="other")
        with self.assertRaises(ValueError):
            Task(self.root, updated).resume(self.record)

    def test_failing_and_absent_tests_are_distinct(self):
        self.file.write_text("raise SystemExit(1)\n")
        self.assertEqual(self.verify()["status"], "failed")
        self.assertEqual(assess(["a"], [], "v")["status"], "unknown")
        missing = run_check(
            "none", ["a-program-that-does-not-exist-42"], self.root, "v", timeout=2, env={}
        )
        self.assertIsNone(missing["ok"])

    def test_timeout_is_unknown(self):
        hit = run_check(
            "slow",
            [sys.executable, "-c", "import time;time.sleep(2)"],
            self.root,
            "v",
            timeout=0.05,
            env={},
        )
        self.assertIsNone(hit["ok"])
        self.assertEqual(hit["reason"], "timeout")

    def test_no_pass_from_empty_or_duplicate_evidence(self):
        with self.assertRaises(ValueError):
            assess([], [], "v")
        r = {"name": "a", "revision": "v", "ok": True}
        with self.assertRaises(ValueError):
            assess(["a"], [r, r], "v")
        self.assertEqual(assess(["a"], [r], "v2")["status"], "unknown")
        self.assertEqual(assess(["a"], [dict(r, ok=1)], "v")["status"], "unknown")

    def test_no_side_effects_on_resume(self):
        self.verify()
        before = self.record.read_bytes()
        self.t.resume(self.record)
        self.assertEqual(self.record.read_bytes(), before)

    def test_workspace_boundary(self):
        for leaf in ("../state.json", str(self.file)):
            with self.assertRaises(ValueError):
                Task(self.root, dict(self.plan, track=[leaf])).version()

    def test_discard_check_that_mutates_tracked_input(self):
        self.file.write_text("open('entry.py','w').write('changed')\n")
        with self.assertRaises(RuntimeError):
            self.verify()
