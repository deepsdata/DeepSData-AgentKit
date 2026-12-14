import json
import unittest
import tempfile
from pathlib import Path
from copy import deepcopy

from agent_run_checks import Run, inspect_calls, prepare
from agent_run_checks.wire import Rejected, checked_stream, validate_response


def call(name, args, i=0):
    return dict(
        id="c" + str(i), type="function", function=dict(name=name, arguments=json.dumps(args))
    )


def request(user="Fix the local application"):
    return dict(
        model="model-A",
        tools=[
            dict(type="function", function=dict(name=n))
            for n in (
                "bash",
                "terminal",
                "read",
                "read_file",
                "edit",
                "write",
                "write_file",
                "other",
            )
        ],
        messages=[dict(role="system", content="engineering"), dict(role="user", content=user)],
    )


def pair(b, c, out):
    b["messages"].extend(
        [
            dict(role="assistant", tool_calls=[c]),
            dict(role="tool", tool_call_id=c["id"], content=out),
        ]
    )


def frame(delta, finish=None):
    return (
        b"data: "
        + json.dumps(dict(choices=[dict(delta=delta, index=0, finish_reason=finish)])).encode()
        + b"\n"
    )


def proposal(name="read", finish="tool_calls"):
    return [
        frame({"role": "assistant"}),
        b"\n",
        frame(
            {
                "tool_calls": [
                    dict(
                        index=0,
                        id="id",
                        type="function",
                        function={"name": name, "arguments": '{"path":"a'},
                    )
                ]
            }
        ),
        b"\n",
        frame({"tool_calls": [{"index": 0, "function": {"arguments": '.py"}'}}]}),
        b"\n",
        frame({}, finish),
        b"\n",
        b"data: [DONE]\n",
        b"\n",
    ]


class Checks(unittest.TestCase):
    def sample(self, read="read", cmd="bash", change=False):
        b = request()
        for i in range(4):
            c = (
                call(cmd, dict(command="cat a.py"), i)
                if i % 2
                else call(read, dict(path="a.py"), i)
            )
            pair(b, c, ("changed" if i == 2 and change else "text") * 650)
        return b, call(read, dict(path="a.py"), 4)

    def test_both_adapters(self):
        for names in (("read", "bash"), ("read_file", "terminal")):
            b, c = self.sample(*names)
            self.assertEqual(inspect_calls(b, [c]).reason, "read_cycle")
            b, c = self.sample(*names, change=True)
            self.assertTrue(inspect_calls(b, [c]).ok)

    def test_mutation_resets_cycle(self):
        b, c = self.sample()
        pair(b, call("edit", {"path": "a.py"}), "saved")
        self.assertTrue(inspect_calls(b, [c]).ok)

    def test_observation_request(self):
        b, c = self.sample()
        b["messages"][1]["content"] = "请持续观察，轮询文件"
        self.assertTrue(inspect_calls(b, [c]).ok)
        self.assertEqual(prepare(b)[1]["folded"], 0)

    def test_partial_pages_do_not_trigger(self):
        b, c = self.sample()
        self.assertTrue(inspect_calls(b, [call("read", dict(path="a.py", offset=80))]).ok)

    def test_write_cycle_across_reads(self):
        b = request()
        c = call("write", dict(path="a.py", content="x"))
        for _ in range(2):
            pair(b, c, "done")
            pair(b, call("read", dict(path="a.py")), "x")
        self.assertEqual(inspect_calls(b, [c]).reason, "write_cycle")
        self.assertTrue(inspect_calls(b, [call("write", dict(content="y", path="a.py"))]).ok)

    def test_noop_edit(self):
        self.assertEqual(
            inspect_calls(request(), [call("edit", dict(oldText="x", newText="x"))]).reason,
            "no_change",
        )

    def test_invalid_and_unknown(self):
        b = request()
        self.assertFalse(inspect_calls(b, [call("unavailable", {})]).ok)
        c = call("read", {})
        c["function"]["arguments"] = "{"
        self.assertFalse(inspect_calls(b, [c]).ok)
        b["tool_choice"] = "none"
        self.assertFalse(inspect_calls(b, [call("read", {})]).ok)

    def test_batch(self):
        c = call("read", dict(path="f"))
        self.assertEqual(inspect_calls(request(), [c, c]).reason, "duplicate_batch")

    def test_schema_and_tool_choice(self):
        b = request()
        b["tools"][0]["function"]["parameters"] = {"required": ["command"]}
        self.assertEqual(inspect_calls(b, [call("bash", {})]).reason, "missing_argument")
        b["tool_choice"] = {"type": "function", "function": {"name": "read"}}
        self.assertFalse(inspect_calls(b, [call("bash", dict(command="x"))]).ok)

    def test_allowlist(self):
        run = Run("work", allow_tools=["read"])
        b, _ = run.begin(request())
        self.assertTrue(run.inspect(b, [call("read", {})]).ok)
        self.assertFalse(run.inspect(b, [call("bash", {})]).ok)

    def test_copy_and_lossless_anchor(self):
        b, c = self.sample()
        old = deepcopy(b)
        run = Run("work")
        x, m = run.begin(b)
        self.assertEqual(m["folded"], 2)
        self.assertEqual(b, old)
        self.assertEqual(x["messages"][3], old["messages"][3])
        self.assertFalse(run.inspect(x, [c]).ok)
        self.assertEqual(prepare(b, compact=False)[0], b)

    def test_disk_checkpoint_scope_and_no_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.json"
            r = Run("work", path)
            b, _ = r.begin(request("secret-sentinel"))
            r.commit(b)
            self.assertNotIn("secret-sentinel", path.read_text())
            fresh = Run("work", path)
            b["messages"].append({"role": "assistant", "content": "ack"})
            self.assertEqual(fresh.begin(b)[1]["prefix_messages"], 2)
            with self.assertRaises(ValueError):
                Run("other", path)

    def test_model_tools_history_and_cache_flag(self):
        r = Run("work")
        b = request()
        r.commit(b)
        for changed in (
            dict(b, model="B"),
            dict(b, cache_prompt=False),
            dict(b, tools=[]),
            request("changed"),
            dict(b, lora=[]),
        ):
            self.assertEqual(r.begin(changed)[1]["prefix_messages"], 0)
        r.invalidate()
        self.assertEqual(r.begin(b)[1]["prefix_messages"], 0)

    def test_missing_tool_receipt_no_fold(self):
        b = request()
        b["messages"].append({"role": "tool", "tool_call_id": "bad", "content": "x" * 5000})
        self.assertEqual(prepare(b)[0], b)


class Wire(unittest.TestCase):
    def test_fragmented_roundtrip(self):
        chunks = proposal()
        self.assertEqual(list(checked_stream(Run("s"), request(), chunks)), chunks)

    def test_reselect_once(self):
        held = []

        def retry(b):
            held.append(b)
            return proposal()

        raw = b"".join(checked_stream(Run("s"), request(), proposal("bad"), retry=retry))
        self.assertEqual(len(held), 1)
        self.assertNotIn(b'"bad"', raw)
        self.assertIn(b'"read"', raw)

    def test_invalid_reselection_stops(self):
        with self.assertRaises(Rejected):
            list(
                checked_stream(
                    Run("s"), request(), proposal("bad"), retry=lambda b: proposal("bad")
                )
            )

    def test_no_partial_or_replayed_tool(self):
        for chunks in (proposal()[:-2], proposal(finish="length"), proposal()[:3]):
            output = []
            with self.assertRaises(Rejected):
                for line in checked_stream(
                    Run("s"), request(), chunks, retry=lambda b: self.fail()
                ):
                    output.append(line)
            self.assertNotIn(b"tool_calls", b"".join(output))

    def test_text_prevents_retry(self):
        with self.assertRaises(Rejected):
            list(
                checked_stream(
                    Run("s"),
                    request(),
                    [frame({"content": "visible"})] + proposal("bad"),
                    retry=lambda b: self.fail(),
                )
            )

    def test_reselection_records_actual_prefix(self):
        run = Run("trial")
        original = request()
        first, _ = run.begin(original)
        data = b"".join(checked_stream(run, first, proposal("bad"), retry=lambda b: proposal()))
        self.assertEqual(data.count(b'"role"'), 1)
        run.commit(first)
        self.assertEqual(run.begin(original)[1]["prefix_messages"], 0)

    def test_invalid_tool_indices(self):
        for d in (
            [dict(index=1, function={"name": "read", "arguments": "{}"})],
            [dict(index=0, type="other", function={"name": "read", "arguments": "{}"})],
            [],
        ):
            src = [frame({"tool_calls": d}, "tool_calls"), b"data: [DONE]\n"]
            with self.assertRaises(Rejected):
                list(checked_stream(Run("trial"), request(), src))

    def test_response_json(self):
        reply = dict(
            choices=[dict(message={"tool_calls": [call("bad", {})]}, finish_reason="tool_calls")]
        )
        with self.assertRaises(Rejected):
            validate_response(Run("s"), request(), reply)

    def test_size(self):
        with self.assertRaises(Rejected):
            list(checked_stream(Run("s"), request(), proposal(), limit=25))
