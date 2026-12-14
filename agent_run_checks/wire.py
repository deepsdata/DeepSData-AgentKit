"""Single-choice Chat Completions. Callers provide a complete JSON object or SSE lines."""

import json
from .core import Verdict


class Rejected(Exception):
    def __init__(self, verdict):
        self.verdict = verdict
        super().__init__(verdict.reason)


def validate_response(run, body, reply):
    if len(reply.get("choices", [])) != 1:
        raise ValueError("Expected a single completion")
    choice = reply["choices"][0]
    msg = choice["message"]
    if msg.get("function_call"):
        raise Rejected(Verdict("legacy_function_call"))
    calls = msg.get("tool_calls") or []
    if not isinstance(calls, list) or (not calls and choice.get("finish_reason") == "tool_calls"):
        raise Rejected(Verdict("incomplete_batch"))
    if calls and choice.get("finish_reason") not in ("stop", "tool_calls"):
        raise Rejected(Verdict("incomplete_batch"))
    verdict = run.inspect(body, calls)
    if not verdict.ok:
        raise Rejected(verdict)
    return reply


def checked_stream(run, body, src, *, retry=None, event=None, limit=16 * 1024 * 1024):
    """SSE with one JSON object per data line. Never send a partial tool call downstream."""
    batch, held = {}, []
    prefix = []
    prefix_bytes = 0
    finished = None
    visible = False
    total = 0
    done = False
    for line in src:
        if not isinstance(line, bytes):
            raise TypeError("Expected bytes split on newlines")
        if line.startswith(b"data:"):
            raw = line[5:].strip()
            if raw == b"[DONE]":
                done = True
            elif raw:
                if done:
                    raise ValueError("Event after end")
                obj = json.loads(raw)
                if obj.get("error"):
                    raise ValueError("Upstream error")
                for ch in obj.get("choices", []):
                    if finished or len(obj["choices"]) != 1:
                        raise ValueError("Repeated choice or delta after finish")
                    if ch.get("index", 0) != 0:
                        raise ValueError("Expected choice 0")
                    if ch.get("finish_reason"):
                        finished = ch["finish_reason"]
                    d = ch.get("delta") or {}
                    if d.get("function_call"):
                        raise Rejected(Verdict("legacy_function_call"))
                    for i, c in enumerate(d.get("tool_calls") or []):
                        key = c.get("index", i)
                        if type(key) is not int or not 0 <= key < 1024:
                            raise ValueError("Invalid tool index")
                        if c.get("type") not in (None, "function"):
                            raise Rejected(Verdict("unavailable_tool"))
                        part = batch.setdefault(key, {"name": [], "arguments": []})
                        fn = c.get("function") or {}
                        for k in part:
                            if fn.get(k) is not None:
                                if not isinstance(fn[k], str):
                                    raise ValueError("Invalid tool fragment")
                                part[k].append(fn[k])
                    if not batch and (d.get("content") or d.get("reasoning_content")):
                        visible = True
        elif line.strip() and not line.startswith(b":"):
            raise ValueError("Unsupported SSE field")
        if not batch:
            if finished == "tool_calls":
                raise Rejected(Verdict("incomplete_batch"))
            if done and not finished:
                raise ValueError("No finish reason")
            # A retry has its own response ID. Do not leak the first role-only frame.
            if not visible and not finished and not line.startswith(b":"):
                prefix_bytes += len(line)
                if prefix_bytes > limit:
                    raise Rejected(Verdict("oversize_batch"))
                prefix.append(line)
                continue
            if prefix and not line.startswith(b":"):
                yield from prefix
                prefix.clear()
            yield line
            continue
        total += len(line)
        if total > limit:
            raise Rejected(Verdict("oversize_batch"))
        held.append(line)
    if not finished or not done:
        raise Rejected(Verdict("incomplete_batch"))
    if not batch:
        return
    if set(batch) != set(range(len(batch))):
        raise Rejected(Verdict("incomplete_batch"))
    if finished not in ("tool_calls", "stop"):
        raise Rejected(Verdict("incomplete_batch"))
    calls = [{"function": {k: "".join(v) for k, v in part.items()}} for part in batch.values()]
    verdict = run.inspect(body, calls)
    if verdict.ok:
        yield from prefix
        yield from held
        return
    if event:
        event(verdict.reason)
    if retry is None or visible:
        raise Rejected(verdict)
    revised = run.revised(body, verdict)
    yield from checked_stream(run, revised, retry(revised), event=event, limit=limit)
