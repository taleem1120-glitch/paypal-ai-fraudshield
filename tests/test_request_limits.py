import asyncio
import unittest
from enterprise_core.request_limits import BoundedRequestBody


async def echo(scope, receive, send):
    msg = await receive()
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": msg["body"]})


async def invoke(app, chunks, headers=()):
    messages = iter({"type": "http.request", "body": b,
                     "more_body": i < len(chunks)-1}
                    for i, b in enumerate(chunks))
    out = []
    async def receive():
        return next(messages)
    async def send(msg):
        out.append(msg)
    await app({"type": "http", "headers": list(headers)}, receive, send)
    return out


class RequestLimitTests(unittest.IsolatedAsyncioTestCase):
    async def test_fragmented_and_exact_limit(self):
        app = BoundedRequestBody(echo, max_bytes=4)
        out = await invoke(app, [b"ab", b"cd"])
        self.assertEqual(out[0]["status"], 200)
        self.assertEqual(out[1]["body"], b"abcd")
        self.assertEqual((await invoke(app, [b"ab", b"cde"]))[0]["status"], 413)

    async def test_declared_length(self):
        app = BoundedRequestBody(echo, max_bytes=4)
        for headers, status in [
            ([(b"content-length", b"2")], 400),
            ([(b"content-length", b"5")], 413),
            ([(b"content-length", b"3"), (b"content-length", b"3")], 400),
            ([(b"content-length", b"-1")], 400),
            ([(b"content-length", b"3")], 200),
        ]:
            self.assertEqual((await invoke(app, [b"abc"], headers))[0]["status"], status)

    async def test_ambiguous_headers_rejected_without_reading_body(self):
        app = BoundedRequestBody(echo)
        for headers in [
            [(b"authorization", b"Bearer test-a"), (b"Authorization", b"Bearer test-b")],
            [(b"content-length", b"3"), (b"transfer-encoding", b"chunked")],
            [(b"transfer-encoding", b"chunked"), (b"Transfer-Encoding", b"chunked")],
        ]:
            with self.subTest(headers=headers):
                out = []
                async def receive():
                    self.fail("ambiguous request must not read the body")
                async def send(msg):
                    out.append(msg)
                await app({"type":"http","headers":headers},receive,send)
                self.assertEqual(out[0]["status"],400)
                self.assertIn((b"cache-control",b"no-store"),out[0]["headers"])
                self.assertEqual(app.inflight,0)

    async def test_declared_overrun_rejected_before_more_chunks(self):
        app = BoundedRequestBody(echo, max_bytes=10)
        out = []
        reads = 0
        async def receive():
            nonlocal reads
            reads += 1
            if reads > 1:
                self.fail("overrun must reject immediately")
            return {"type":"http.request","body":b"abcd","more_body":True}
        async def send(msg):
            out.append(msg)
        await app({"type":"http","headers":[(b"content-length",b"3")]},receive,send)
        self.assertEqual(out[0]["status"],400)
        self.assertEqual(app.inflight,0)

    async def test_unambiguous_chunked_body_is_supported(self):
        app = BoundedRequestBody(echo)
        out = await invoke(app,[b"a",b"bc"],[(b"transfer-encoding",b"chunked")])
        self.assertEqual(out[0]["status"],200)
        self.assertEqual(out[1]["body"],b"abc")

    async def test_capacity_and_timeout_release(self):
        app = BoundedRequestBody(echo, read_timeout=0.05, max_inflight=1)
        entered = asyncio.Event()
        out = []
        async def slow():
            entered.set()
            await asyncio.Event().wait()
        async def send(msg):
            out.append(msg)
        task = asyncio.create_task(app({"type": "http", "headers": []}, slow, send))
        await entered.wait()
        self.assertEqual((await invoke(app, [b"x"]))[0]["status"], 503)
        await task
        self.assertEqual(out[0]["status"], 408)
        self.assertEqual(app.inflight, 0)
        self.assertEqual((await invoke(app, [b"x"]))[0]["status"], 200)

    async def test_disconnect_releases_slot(self):
        app = BoundedRequestBody(echo)
        async def receive():
            return {"type": "http.disconnect"}
        async def send(msg):
            self.fail("disconnected request must not respond")
        await app({"type": "http", "headers": []}, receive, send)
        self.assertEqual(app.inflight, 0)


if __name__ == "__main__":
    unittest.main()
