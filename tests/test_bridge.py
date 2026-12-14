"""End-to-end loopback tests. Only local fixtures receive the synthetic credentials."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest
import urllib.request
import urllib.error
import secrets
from agent_run_checks.bridge import Client, server, upstream_url


@contextmanager
def running(s):
    with s:
        t = threading.Thread(target=lambda: s.serve_forever(0.03), daemon=True)
        t.start()
        try:
            yield s
        finally:
            s.shutdown()
            t.join()


def base(s):
    return f"http://127.0.0.1:{s.server_port}/v1"


def event(d, finish=None):
    return (
        b"data: "
        + json.dumps({"choices": [{"index": 0, "delta": d, "finish_reason": finish}]}).encode()
        + b"\n\n"
    )


def proposal(name):
    return {"id": "id", "type": "function", "function": {"name": name, "arguments": '{"path":"x"}'}}


def stream(name):
    return (
        event({"role": "assistant"})
        + event({"tool_calls": [dict(proposal(name), index=0)]})
        + event({}, "tool_calls")
        + b"data: [DONE]\n\n"
    )


class Mock(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        s = self.server
        s.wire.append(
            (
                self.path,
                self.headers.get("Authorization"),
                json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
            )
        )
        status, reply = s.queue.pop(0)
        self.send_response(status)
        if status == 307:
            self.send_header("Location", base(s) + "/elsewhere")
        self.end_headers()
        self.wfile.write(reply)


class Bridge(unittest.TestCase):
    def setUp(self):
        m = running(ThreadingHTTPServer(("127.0.0.1", 0), Mock))
        upstream = m.__enter__()
        self.addCleanup(m.__exit__, None, None, None)
        self.m = upstream
        upstream.queue = []
        upstream.wire = []
        self.key = secrets.token_hex(24)
        self.local = secrets.token_hex(24)
        self.events = []
        proxy = running(
            server(
                client=Client(base(upstream), self.key),
                model="test-model",
                scope="test-run",
                token=self.local,
                emit=lambda event, data: self.events.append((event, data)),
                briefing=lambda: "operator-handoff",
                allow_tools=["read"],
            )
        )
        self.s = proxy.__enter__()
        self.addCleanup(proxy.__exit__, None, None, None)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.b = {
            "model": "test-model",
            "messages": [{"role": "user", "content": "Please check"}],
            "tools": [{"type": "function", "function": {"name": n}} for n in ("read", "write")],
        }

    def request(self, body=None, token=None):
        url = base(self.s) + ("/models" if body is None else "/chat/completions")
        req = urllib.request.Request(
            url,
            None if body is None else json.dumps(body).encode(),
            headers={"Authorization": "Bearer " + (token or self.local)},
        )
        try:
            with self.opener.open(req, timeout=3) as reply:
                return reply.status, reply.read()
        except urllib.error.HTTPError as exc:
            with exc:
                return exc.code, exc.read()

    def test_models_and_auth(self):
        self.assertEqual(self.request(token="invalid")[0], 401)
        self.assertEqual(json.loads(self.request()[1])["data"][0]["id"], "test-model")
        self.assertEqual(self.request(self.b, self.key)[0], 401)
        self.assertEqual(self.m.wire, [])

    def test_model_and_choices(self):
        for kw in (dict(model="other"), dict(n=2), dict(messages=[]), dict(stream=1)):
            self.assertEqual(self.request(dict(self.b, **kw))[0], 400)
        self.assertEqual(self.m.wire, [])

    def test_text_mode_does_not_offer_tools(self):
        self.s.reply_only = True
        self.s.retry = False
        self.m.queue = [(200, stream("read"))]
        status, data = self.request(dict(self.b, stream=True))
        self.assertEqual(status, 422)
        self.assertNotIn("tools", self.m.wire[0][2])
        self.assertNotIn(b"tool_calls", data)

    def test_opt_in_cuts_before_tool_delivery(self):
        self.s.stop_repetition = True
        self.m.queue = [
            (
                200,
                event({"content": "We should review the earlier options. " * 100}) + stream("read"),
            )
        ]
        status, data = self.request(dict(self.b, stream=True))
        self.assertEqual(status, 422)
        self.assertIn(b"repetitive_text", data)
        self.assertNotIn(b"tool_calls", data)
        self.assertFalse(self.s.run._last)

    def test_single_writer(self):
        with self.s.gate:
            self.assertEqual(self.request(self.b)[0], 409)
        self.assertEqual(self.m.wire, [])

    def test_streamed_retry_and_handoff(self):
        self.m.queue = [(200, stream("write")), (200, stream("read"))]
        status, data = self.request(dict(self.b, stream=True))
        self.assertEqual(status, 200)
        self.assertIn(b'"read"', data)
        self.assertNotIn(b'"write"', data)
        self.assertEqual(data.count(b"[DONE]"), 1)
        self.assertEqual(len(self.m.wire), 2)
        path, auth, body = self.m.wire[0]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(auth, "Bearer " + self.key)
        self.assertEqual(body["messages"][0], {"role": "user", "content": "operator-handoff"})
        self.assertEqual(body["tools"], self.b["tools"][:1])
        self.assertNotIn("Please check", str(self.events))
        self.assertIsNone(self.s.run._source)

    def test_truncated_call_never_exposed(self):
        self.m.queue = [(200, stream("read").split(b"data: [DONE]")[0])]
        status, data = self.request(dict(self.b, stream=True))
        self.assertIn(b"error", data)
        self.assertNotIn(b"tool_calls", data)
        self.assertEqual(self.s.run._last, {})
        self.assertIsNone(self.s.run._source)

    def test_nonstream_retry_exhaustion(self):
        msg = {
            "choices": [
                {"message": {"tool_calls": [proposal("write")]}, "finish_reason": "tool_calls"}
            ]
        }
        self.m.queue = [(200, json.dumps(msg).encode())] * 2
        self.assertEqual(self.request(self.b)[0], 422)
        self.assertEqual(len(self.m.wire), 2)
        self.assertFalse(self.s.run._last)

    def test_preserve_status_no_secrets(self):
        self.m.queue = [(503, b"sentinel-only")]
        status, data = self.request(self.b)
        self.assertEqual(status, 503)
        self.assertNotIn(b"sentinel", data)
        self.assertNotIn(self.key.encode(), data)

    def test_no_redirect(self):
        self.m.queue = [(307, b"")]
        self.assertEqual(self.request(self.b)[0], 502)
        self.assertEqual(len(self.m.wire), 1)

    def test_url_rules(self):
        for url in (
            "http://example.org",
            "https://a:b@example.org",
            "https://example.org/v1?x=y",
            "file:///local",
        ):
            with self.assertRaises(ValueError):
                upstream_url(url)
        self.assertEqual(
            upstream_url("https://example.org/v1/"), "https://example.org/v1/chat/completions"
        )

    def test_json_success(self):
        reply = {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]}
        self.m.queue = [(200, json.dumps(reply).encode())]
        self.assertEqual(json.loads(self.request(self.b)[1]), reply)
        self.assertEqual(self.s.run._last["seq"], 1)

    def test_language_retry_is_one_and_tool_free(self):
        self.s.run.guard_turns = True
        draft = "Let me think about that once again. Let me check how to answer a second time."
        prompt = dict(self.b, messages=[{"role": "user", "content": "请说明结果"}],
                      reasoning_effort="xhigh", max_tokens=16384)
        def answer(content):
            return json.dumps({"choices": [{"message": {"content": content},
                                            "finish_reason": "stop"}]}).encode()
        self.m.queue = [(200, answer(draft)), (200, answer("还没重测。"))]
        status, data = self.request(prompt)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)["choices"][0]["message"]["content"], "还没重测。")
        self.assertEqual(len(self.m.wire), 2)
        revised = self.m.wire[1][-1]
        self.assertNotIn("tools", revised)
        self.assertEqual(revised["reasoning_effort"], "xhigh")
        self.assertEqual(revised["max_tokens"], 16384)

    def test_language_stream_retry(self):
        self.s.run.guard_turns = True
        draft = "Let me think about that once again. Let me check how to answer a second time."
        prompt = dict(self.b, stream=True, messages=[{"role": "user", "content": "请说明结果"}])
        def answer(txt):
            return (event({"role": "assistant"}) + event({"content": txt[:30]}) +
                    event({"content": txt[30:]}) + event({}, "stop") + b"data: [DONE]\n\n")
        self.m.queue = [(200, answer(draft)), (200, answer("已改，待测。"))]
        status, data = self.request(prompt)
        self.assertEqual(status, 200)
        self.assertNotIn(b"Let me", data)
        self.assertIn(json.dumps("已改，待测。").encode(), data)
        self.assertEqual(len(self.m.wire), 2)

    def test_shared_retry_limit(self):
        self.s.run.guard_turns = True
        draft = "Let me think about that once again. Let me check how to answer a second time."
        prompt = dict(self.b, stream=True, messages=[{"role": "user", "content": "请说明结果"}])
        self.m.queue = [(200, stream("write")), (200, event({"content": draft}))]
        status, data = self.request(prompt)
        self.assertEqual(status, 422)
        self.assertNotIn(b"Let me", data)
        self.assertNotIn(b"tool_calls", data)
        self.assertEqual(len(self.m.wire), 2)

    def test_streamed_reasoning_prevents_regeneration(self):
        self.s.run.guard_turns = True
        draft = "Let me think about that once again. Let me check how to answer a second time."
        prompt = dict(self.b, stream=True, messages=[{"role": "user", "content": "请说明结果"}])
        self.m.queue = [(200, event({"reasoning_content": "preserved"}) +
                              event({"content": draft}) + event({}, "stop") +
                              b"data: [DONE]\n\n")]
        status, data = self.request(prompt)
        self.assertEqual(status, 200)
        self.assertIn(b"preserved", data)
        self.assertNotIn(b"Let me", data)
        self.assertIn(b"visible_draft", data)
        self.assertEqual(len(self.m.wire), 1)
        self.assertFalse(self.s.run._last)
