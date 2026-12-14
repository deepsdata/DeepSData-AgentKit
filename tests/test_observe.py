import unittest

from agent_run_checks.observe import Observation
from agent_run_checks.wire import Rejected


class Timing(unittest.TestCase):
    def test_missing_timings_remain_unknown(self):
        o = Observation()
        o.response({"choices": [{"delta": {"reasoning_content": "internal"}}]})
        self.assertIsNone(o.summary()["first_text_s"])
        self.assertIsNone(o.summary()["decode_tps"])
        self.assertIsNone(o.summary()["cache_tokens"])

    def test_separate_generation_and_delivery(self):
        now = [2.0]
        o = Observation(clock=lambda: now[0])
        now[0] = 3.2
        o.line(b'data: {"choices":[{"delta":{"content":"private"}}]}\n')
        now[0] = 4.5
        o.response(
            {
                "choices": [{"delta": {"tool_calls": [{"id": "trace"}]}}],
                "timings": {
                    "cache_n": 0,
                    "predicted_per_second": 39,
                    "prompt_n": 11,
                    "prompt_ms": 250,
                },
            }
        )
        s = o.summary()
        self.assertEqual((s["first_text_s"], s["first_tool_s"]), (1.2, 2.5))
        self.assertEqual(
            (s["cache_tokens"], s["decode_tps"], s["new_tokens"], s["input_ms"]), (0, 39, 11, 250)
        )
        self.assertNotIn("private", str(s))

    def test_prose_signal_only_by_default(self):
        o = Observation()
        for _ in range(120):
            o.prose("I should think this through again. ")
        self.assertGreater(o.summary()["repeat_at_chars"], 0)
        self.assertFalse(o.text)

    def test_report_and_stop_are_distinct(self):
        o = Observation(stop_repetition=True)
        with self.assertRaises(Rejected) as caught:
            o.prose("现在要重新检查之前做过的每一个步骤。\n" * 180)
        self.assertEqual(caught.exception.verdict.reason, "repetitive_text")

    def test_ignore_fenced_code(self):
        o = Observation(stop_repetition=True)
        o.prose(
            "\x60\x60\x60py\n"
            + "print('Repeated code examples go here')\n" * 120
            + "\x60\x60\x60\n"
        )
        self.assertIsNone(o.summary()["repeat_at_chars"])

    def test_normal_long_text_is_preserved(self):
        o = Observation(stop_repetition=True)
        for i in range(2000):
            o.prose(f"{i} / {i + 1} = {i / (1 + i)}\n")
        self.assertIsNone(o.summary()["repeat_at_chars"])
        self.assertLessEqual(len(o.text), 16384)
