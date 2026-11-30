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
