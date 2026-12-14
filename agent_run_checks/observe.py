"""Content-free timing and repetition diagnostics for a single delivered response."""

import json
import math
import re
import time
from collections import Counter

from .core import Verdict
from .wire import Rejected


def repeated_sections(text):
    """Flag repeated long prose within a rolling window. This is an advisory signal."""
    text = re.sub(
        r"(?ms)^[ \t]*(?:\x60\x60\x60|~~~).*?(?:^[ \t]*(?:\x60\x60\x60|~~~)|\Z)", "", text
    )
    lines = [s for s in text.splitlines() if s and not s.startswith(("    ", "\t", ">", "|"))]
    sentences = [s.casefold().strip() for s in re.split(r"[.!?。！？\n]+", "\n".join(lines))]
    counts = Counter(
        s for s in sentences if 12 <= len(s) <= 240 and sum(c.isalpha() for c in s) >= 10
    )
    repeated = sum((n - 1) * len(s) for s, n in counts.items() if n >= 3)
    prefixes = Counter()
    for sentence in sentences:
        words = re.findall(r"[^\W\d_]+", sentence)
        if len(words) >= 3:
            prefix = " ".join(words[:4])
            if len(prefix) >= 13:
                prefixes[prefix] += 1
    # Multiple repeated sentence openings are stronger evidence than one stock phrase.
    common = [n for _, n in prefixes.most_common(3) if n >= 3]
    return (max(counts.values(), default=0) >= 6 and repeated >= 128) or (
        len(common) >= 2 and sum(common) >= 12
    )


class Observation:
    """Inspect visible content only. Do not record prompts, output, tool arguments or hidden text."""

    def __init__(self, *, stop_repetition=False, clock=time.monotonic):
        self.stop_repetition = stop_repetition
        self.clock = clock
        self.start = clock()
        self.text = ""
        self.length = 0
        self.next_sample = 1400
        self.metrics = dict(
            first_text_s=None,
            first_tool_s=None,
            repeat_at_chars=None,
            cache_tokens=None,
            new_tokens=None,
            input_ms=None,
            output_tokens=None,
            decode_tps=None,
        )

    def elapsed(self):
        return round(self.clock() - self.start, 4)

    def prose(self, value):
        if not value or not isinstance(value, str):
            return
        if self.metrics["first_text_s"] is None:
            self.metrics["first_text_s"] = self.elapsed()
        if self.metrics["repeat_at_chars"] is not None:
            return
        for start in range(0, len(value), 512):
            chunk = value[start : start + 512]
            self.text = (self.text + chunk)[-16384:]
            self.length += len(chunk)
            if self.length >= self.next_sample:
                self.next_sample = self.length + 512
                if repeated_sections(self.text):
                    self.metrics["repeat_at_chars"] = self.length
                    self.text = ""
                    if self.stop_repetition and self.metrics["first_tool_s"] is None:
                        raise Rejected(Verdict("repetitive_text"))
                    break

    def response(self, obj):
        # Accept only finite, nonnegative numbers. A missing backend field stays unknown.
        fields = {
            "cache_n": "cache_tokens",
            "prompt_n": "new_tokens",
            "prompt_ms": "input_ms",
            "predicted_n": "output_tokens",
            "predicted_per_second": "decode_tps",
        }
        timing = obj.get("timings")
        if isinstance(timing, dict):
            for key, name in fields.items():
                v = timing.get(key)
                if type(v) in (int, float) and 0 <= v < 1e16 and math.isfinite(v):
                    self.metrics[name] = v
        for choice in obj.get("choices", []):
            msg = choice.get("delta") or choice.get("message") or {}
            if msg.get("tool_calls") and self.metrics["first_tool_s"] is None:
                self.metrics["first_tool_s"] = self.elapsed()
            self.prose(msg.get("content"))

    def line(self, line):
        if line.startswith(b"data:"):
            payload = line[5:].strip()
            if payload and payload != b"[DONE]":
                self.response(json.loads(payload))

    def summary(self):
        return dict(self.metrics, elapsed_s=self.elapsed())
