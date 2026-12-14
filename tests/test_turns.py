import copy
import json
import unittest

from agent_run_checks import Run
from agent_run_checks.turns import controls_service, english_draft, checked_intro
from agent_run_checks.wire import Rejected


def call(name, params):
    return {"type": "function", "id": "one", "function": {"name": name, "arguments": params}}


def example(prompt):
    return {
        "tools": [{"type": "function", "function": {"name": name}}
                  for name in ("read", "bash", "terminal")],
        "messages": [{"role": "user", "content": "修复购物车，跑测试。"},
                     {"role": "assistant", "content": "公式改了，还没重测。"},
                     {"role": "user", "content": prompt}],
        "reasoning_effort": "xhigh",
        "max_tokens": 16384,
    }


class Turns(unittest.TestCase):
    def test_unchanged_defaults(self):
        original = example("修好了吗？")
        body, _ = Run("a").begin(original)
        self.assertEqual(original, body)

    def test_question_and_request(self):
        for query in ("修好了吗？", "问题解决了吗？", "会说中文吗你？", "说人话。", "结论是啥？"):
            req = dict(example(query), tool_choice="auto", parallel_tool_calls=True)
            original = copy.deepcopy(req)
            run = Run("a", guard_turns=True)
            body, info = run.begin(req)
            self.assertTrue(info["reply_only"])
            self.assertFalse(any(k in body for k in ("tools", "tool_choice", "parallel_tool_calls")))
            self.assertEqual(body["reasoning_effort"], "xhigh")
            self.assertEqual(body["max_tokens"], 16384)
            self.assertFalse(run.inspect(body, [call("read", {"path": "x"})]).ok)
            self.assertEqual(req, original)
            for next_turn in ("再跑一遍测试。", "修好了吗？再跑一遍测试。", "用中文重写这个文件"):
                body, info = run.begin(example(next_turn))
                self.assertFalse(info["reply_only"])
                self.assertEqual(len(body["tools"]), 3)

    def test_ambiguous_tasks_keep_tools(self):
        base = example("用中文回答")
        for req in [dict(base, response_format={"type": "json_object"}),
                    dict(base, tool_choice="required"), dict(base, messages=base["messages"][-1:]),
                    example("翻译成中文"), example("用英语说一下进度")]:
            self.assertTrue(Run("a", guard_turns=True).begin(req)[0]["tools"])

    def test_repeated_denial_in_same_turn(self):
        proposal = call("read", {"path": "one"})
        req = example("检查结果。")
        req["messages"] += [{"role": "assistant", "tool_calls": [proposal]},
                            {"role": "tool", "tool_call_id": "one", "content": "Permission denied"}]
        run = Run("a", guard_turns=True)
        body, _ = run.begin(req)
        self.assertEqual(run.inspect(body, [proposal]).reason, "permission_denied")
        self.assertTrue(run.inspect(body, [call("read", {"path": "two"})]).ok)
        req["messages"].append({"role": "user", "content": "文件权限已更新，请核对。"})
        self.assertTrue(run.inspect(run.begin(req)[0], [proposal]).ok)

    def test_host_controls(self):
        run = Run("a", protect_services=["worker"])
        body, _ = run.begin(example("查看服务状态"))
        for command in ["worker server restart", "systemctl --user stop worker.service",
                        "bash -lc 'worker gateway stop'", "cd x && /opt/bin/worker restart"]:
            self.assertEqual(run.inspect(body, [call("bash", {"command": command})]).reason,
                             "host_lifecycle")
        for command in ["worker server status", "grep 'worker restart' log", "other restart"]:
            self.assertFalse(controls_service(command, {"worker"}))

    def test_invalid_service_names(self):
        for value in ["worker", [""], ["/opt/service"], ["   "]]:
            with self.assertRaises(ValueError):
                Run("z", protect_services=value)

    def test_intro_does_not_modify_reasoning(self):
        lines = [b"data: " + json.dumps({"choices": [{"delta": {
            "reasoning_content": "x" * 570000}}]}).encode() + b"\n"]
        self.assertEqual(list(checked_intro(lines)), lines)
        self.assertFalse(english_draft("Pi and Hermes 的测试通过了。"))
        self.assertFalse(english_draft("    ```\nLet me check. Let me review. " * 10))

    def test_fragments(self):
        chunks = ["Let me check ", "the output again, then ", "let me think about how to proceed."]
        lines = [b"data: " + json.dumps({"choices": [{"delta": {"content": x}}]}).encode()
                 + b"\n" for x in chunks]
        with self.assertRaises(Rejected):
            next(checked_intro(lines))

