"""Small, explicit run checkpoints. Never persist prompts, commands or results here."""

import json
import os
import tempfile
from pathlib import Path
from .core import fingerprint, prepare, inspect_calls
from .turns import prepare_turn, check_actions


def atomic(path, value):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, delete=False, encoding="utf-8"
    ) as f:
        tmp = Path(f.name)
        try:
            json.dump(value, f, ensure_ascii=False, sort_keys=True, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def identity(request, namespace):
    settings = {
        k: v
        for k, v in request.items()
        if k
        in (
            "model",
            "tools",
            "tool_choice",
            "chat_template_kwargs",
            "reasoning_effort",
            "lora",
            "parallel_tool_calls",
            "response_format",
            "functions",
            "function_call",
        )
    }
    return fingerprint([namespace, settings])


class Run:
    """One writer per run. Advance only after a successfully delivered response."""

    def __init__(self, namespace, checkpoint=None, *, allow_tools=None, guard_turns=False, protect_services=(), **options):
        if not namespace:
            raise ValueError("Supply a stable, unique scope for this run")
        self.namespace = namespace
        self.guard_turns = bool(guard_turns)
        if isinstance(protect_services, str):
            raise ValueError("Pass a collection of names")
        self.protected = frozenset(protect_services)
        if not all(isinstance(s, str) and s.strip() == s and s and "/" not in s for s in self.protected):
            raise ValueError("Supply exact protected service names")
        self.allow_tools = frozenset(allow_tools) if allow_tools is not None else None
        self.path = Path(checkpoint) if checkpoint else None
        self.options = options
        self._last = {}
        self._source = None
        self._prepared = None
        if self.path and self.path.exists():
            saved = json.loads(self.path.read_text("utf-8"))
            if saved.get("version") != 1 or saved.get("scope") != fingerprint(namespace):
                raise ValueError("Checkpoint scope/version mismatch")
            self._last = saved

    def begin(self, request):
        body, info = prepare(request, **self.options)
        if self.allow_tools is not None and "tools" in body:
            body["tools"] = [
                tool
                for tool in body["tools"]
                if tool.get("type") == "function" and tool["function"]["name"] in self.allow_tools
            ]
            if not body["tools"]:
                body.pop("tools")
                body["tool_choice"] = "none"
        if self.guard_turns:
            info["reply_only"] = prepare_turn(body)
        last = self._last
        n = last.get("length", 0)
        history = body["messages"]
        key = identity(body, self.namespace)
        cacheable = body.get("cache_prompt") is not False
        prefix = bool(
            cacheable
            and n
            and n <= len(history)
            and key == last.get("settings")
            and fingerprint(history[:n]) == last.get("prefix")
        )
        info.update(prefix_messages=n if prefix else 0, previous=last.get("seq", 0))
        self._source = request
        self._prepared = body
        return body, info

    def inspect(self, body, calls):
        # Compare the real prior results, not the compacted display placeholders.
        if self._prepared is body:
            body = dict(body, messages=self._source["messages"])
        aliases = self.options.get("aliases")
        verdict = inspect_calls(body, calls, aliases=aliases)
        if not verdict.ok or not (self.guard_turns or self.protected):
            return verdict
        return check_actions(body, calls, self.protected, aliases, self.guard_turns)

    def revised(self, body, verdict):
        """Keep source receipts when the wire copy contains compacted references."""
        from .core import correction

        revised = correction(body, verdict)
        if body is self._prepared:
            self._prepared = revised
        return revised

    def discard(self):
        """Drop in-memory bodies without advancing the committed checkpoint."""
        self._prepared = self._source = None

    def commit(self, body):
        # A replacement proposal can have different messages and tool declarations.
        if self._prepared is not None:
            body = self._prepared
        self.discard()
        messages = body["messages"]
        snapshot = dict(
            version=1,
            scope=fingerprint(self.namespace),
            seq=self._last.get("seq", 0) + 1,
            settings=identity(body, self.namespace),
            prefix=fingerprint(messages),
            length=len(messages) if body.get("cache_prompt") is not False else 0,
        )
        if self.path:
            atomic(self.path, snapshot)
        self._last = snapshot

    def invalidate(self):
        self._prepared = self._source = None
        self._last = dict(
            version=1, scope=fingerprint(self.namespace), seq=self._last.get("seq", 0)
        )
        if self.path:
            atomic(self.path, self._last)
