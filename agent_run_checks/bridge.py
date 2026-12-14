"""Optional single-operator loopback bridge. No shell, tool execution or file uploads."""

import hmac
import ipaddress
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .core import Verdict, fingerprint
from .observe import Observation
from .session import Run
from .turns import checked_intro, english_draft, wants_chinese, plain_turn
from .wire import Rejected, checked_stream, validate_response

MAX_BYTES = 24 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def upstream_url(base):
    u = urllib.parse.urlsplit(base)
    if not u.hostname or u.username is not None or u.password is not None or u.query or u.fragment:
        raise ValueError("Use a base URL without credentials, query or fragment")
    if u.scheme != "https":
        if u.scheme != "http" or not ipaddress.ip_address(u.hostname).is_loopback:
            raise ValueError("Use HTTPS or a numeric loopback base URL")
    return base.rstrip("/") + "/chat/completions"


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def normalize(request):
    if (
        not isinstance(request, dict)
        or not isinstance(request.get("model"), str)
        or not request["model"]
    ):
        raise ValueError("Expected a model")
    if (
        not isinstance(request.get("messages"), list)
        or not request["messages"]
        or not all(isinstance(m, dict) for m in request["messages"])
    ):
        raise ValueError("Expected messages")
    if (
        type(request.get("stream", False)) is not bool
        or type(request.get("n", 1)) is not int
        or request.get("n", 1) != 1
    ):
        raise ValueError("Single choice required")
    if request.get("functions") or request.get("function_call"):
        raise ValueError("Use tool_calls")
    return request


class Client:
    """Authenticated upstream configured by the operator, never selected by a request."""

    def __init__(self, base, key="", timeout=600, fit_native=False):
        self.url = upstream_url(base)
        self.key = key
        self.timeout = timeout
        self.fit_native = fit_native
        self.transport = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    @contextmanager
    def open(self, body):
        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream" if body.get("stream") else "application/json",
        }
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        if self.fit_native:
            headers["X-Qwen4-Fit-Output"] = "native"
        req = urllib.request.Request(self.url, encode(body), headers)
        with self.transport.open(req, timeout=self.timeout) as upstream:
            yield upstream

    def lines(self, body):
        total = 0
        with self.open(body) as reply:
            while True:
                line = reply.readline(MAX_BYTES + 1)
                if not line:
                    return
                total += len(line)
                if total > MAX_BYTES or len(line) > MAX_BYTES:
                    raise ValueError("Stream size limit")
                yield line

    def response(self, body):
        with self.open(body) as reply:
            raw = reply.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("Response size limit")
            return json.loads(raw)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "AgentRunChecks"
    sys_version = ""

    def log_message(self, *args):
        pass

    def authorized(self):
        header = self.headers.get("Authorization", "")
        return hmac.compare_digest(header.encode(), ("Bearer " + self.server.token).encode())

    def respond(self, status, body):
        raw = encode(body)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if not self.authorized():
            return self.respond(401, {"error": {"message": "Unauthorized"}})
        if self.path != "/v1/models":
            return self.respond(404, {"error": {"message": "Unknown endpoint"}})
        self.respond(
            200,
            {
                "object": "list",
                "data": [{"id": self.server.model, "object": "model", "owned_by": "upstream"}],
            },
        )

    def do_POST(self):
        s = self.server
        if self.path != "/v1/chat/completions":
            return self.respond(404, {"error": {"message": "Unknown endpoint"}})
        if not self.authorized():
            return self.respond(401, {"error": {"message": "Unauthorized"}})
        try:
            self.connection.settimeout(60)
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > MAX_BYTES or self.headers.get("Transfer-Encoding"):
                raise ValueError("Body length required")
            request = normalize(json.loads(self.rfile.read(size)))
            if request["model"] != s.model:
                raise ValueError("Model differs from operator selection")
        except (TypeError, ValueError):
            return self.respond(400, {"error": {"message": "Invalid request or model"}})
        if not s.gate.acquire(blocking=False):
            return self.respond(409, {"error": {"message": "Another turn owns this run"}})
        started = False
        monitor = Observation(stop_repetition=s.stop_repetition)
        try:
            if s.reply_only:
                request.pop("tools", None)
                request.pop("tool_choice", None)
            if s.briefing:
                # Handoff is provided at user priority, never elevated to a system instruction.
                messages = request["messages"]
                first = next((i for i, m in enumerate(messages) if m.get("role") == "user"), None)
                if first is None:
                    raise ValueError("Handoff requires a user turn")
                messages.insert(first, {"role": "user", "content": s.briefing()})
            body, stats = s.run.begin(request)
            s.emit("request", stats)
            if not plain_turn(body):
                monitor.stop_repetition = False
            zh = s.run.guard_turns and wants_chinese(body)

            def hold(reason):
                s.emit("held", {"reason": reason})

            if body.get("stream"):
                def source(outbound):
                    stream = s.client.lines(outbound)
                    try:
                        yield from (checked_intro(stream) if zh else stream)
                    finally:
                        if hasattr(stream, "close"):
                            stream.close()

                def frames():
                    # Share one replacement budget across tool and prose errors.
                    used = False

                    def again(revised):
                        nonlocal used
                        used = True
                        return source(revised)

                    try:
                        yield from checked_stream(
                            s.run, body, source(body),
                            retry=again if s.retry else None, event=hold,
                        )
                    except Rejected as err:
                        if (started or used or not s.retry
                                or err.verdict.reason != "visible_draft"):
                            raise
                        hold(err.verdict.reason)
                        fixed = s.run.revised(body, err.verdict)
                        yield from checked_stream(s.run, fixed, source(fixed), event=hold)

                for line in frames():
                    monitor.line(line)
                    if not started:
                        self.send_response(200)
                        self.send_header("Content-Type", "text/event-stream")
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        started = True
                    self.wfile.write(line)
                    self.wfile.flush()
            else:
                def completion(outbound):
                    reply = validate_response(s.run, outbound, s.client.response(outbound))
                    msg = reply["choices"][0]["message"]
                    if zh and not msg.get("tool_calls") and english_draft(msg.get("content")):
                        raise Rejected(Verdict("visible_draft"))
                    return reply

                try:
                    reply = completion(body)
                except Rejected as problem:
                    hold(problem.verdict.reason)
                    if not s.retry or problem.verdict.reason in (
                        "incomplete_batch",
                        "legacy_function_call",
                    ):
                        raise
                    revised = s.run.revised(body, problem.verdict)
                    reply = completion(revised)
                monitor.response(reply)
                started = True
                self.respond(200, reply)
            s.run.commit(body)
            s.emit("complete", monitor.summary())
        except (BrokenPipeError, ConnectionResetError):
            s.emit("disconnect", {})
        except Exception as exc:
            status = 422 if isinstance(exc, Rejected) else 502
            if isinstance(exc, urllib.error.HTTPError):
                status = exc.code if 400 <= exc.code < 600 else 502
                exc.close()
            detail = (
                exc.verdict.reason
                if isinstance(exc, Rejected)
                else "Upstream or validation failure"
            )
            s.emit("incomplete", {"class": type(exc).__name__, **monitor.summary()})
            if not started:
                self.respond(status, {"error": {"message": detail}})
            elif body.get("stream"):
                self.wfile.write(b"data: " + encode({"error": {"message": detail}}) + b"\n\n")
        finally:
            s.run.discard()
            s.gate.release()


def server(
    *,
    client,
    model,
    token,
    scope,
    port=0,
    checkpoint=None,
    emit=None,
    retry=True,
    briefing=None,
    stop_repetition=False,
    reply_only=False,
    **options,
):
    if len(token) < 16 or not model or not scope or token == getattr(client, "key", None):
        raise ValueError("Choose a separate local token of at least 16 characters, model and run")
    run = Run(fingerprint([scope, client.url, model]), checkpoint, **options)
    service = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    service.gate = threading.Lock()
    service.run = run
    service.client = client
    service.token = token
    service.retry = bool(retry and not reply_only)
    service.stop_repetition = stop_repetition
    service.reply_only = reply_only
    service.model = model
    service.briefing = briefing
    service.emit = emit or (lambda name, data: None)
    return service
