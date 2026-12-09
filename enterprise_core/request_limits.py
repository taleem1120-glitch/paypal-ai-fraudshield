"""Bound actual HTTP request bytes before application JSON parsing."""
import asyncio
import json


class BoundedRequestBody:
    def __init__(self, app, max_bytes=1048576, read_timeout=15, max_inflight=32):
        self.app = app
        self.max_bytes = max_bytes
        self.read_timeout = read_timeout
        self.max_inflight = max_inflight
        self.inflight = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = scope.get("headers", [])
        lengths = [v for k, v in headers if k.lower() == b"content-length"]
        encodings = [v for k, v in headers if k.lower() == b"transfer-encoding"]
        credentials = [v for k, v in headers if k.lower() == b"authorization"]
        async def reject(status, detail):
            body = json.dumps({"detail": detail}).encode("utf-8")
            await send({"type": "http.response.start", "status": status,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode()),
                                    (b"cache-control", b"no-store"),
                                    (b"x-content-type-options", b"nosniff")]})
            await send({"type": "http.response.body", "body": body})
        # Reject ambiguous credentials/framing before reading any request bytes.
        # The HTTP server/proxy must independently enforce wire-level framing.
        if len(credentials) > 1:
            return await reject(400, "Ambiguous authorization header.")
        if len(encodings) > 1 or (encodings and lengths):
            return await reject(400, "Ambiguous request framing.")
        if len(lengths) > 1 or (lengths and (
                not lengths[0].isdigit() or len(lengths[0]) > 20)):
            return await reject(400, "Invalid content length.")
        declared = int(lengths[0]) if lengths else None
        if declared is not None and declared > self.max_bytes:
            return await reject(413, "Request exceeds 1 MiB.")
        if self.inflight >= self.max_inflight:
            return await reject(503, "Request capacity temporarily exhausted.")
        self.inflight += 1
        try:
            async with asyncio.timeout(self.read_timeout):
                payload = await self._read_body(receive, declared, reject)
        except TimeoutError:
            # Only the ingestion phase may time out; downstream work is outside this deadline.
            await reject(408, "Request body timeout.")
            return
        else:
            if payload is not None:
                await self._forward(scope, receive, send, payload)
        finally:
            self.inflight -= 1

    async def _read_body(self, receive, declared, reject):
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                return await reject(400, "Invalid request stream.")
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_bytes:
                return await reject(413, "Request exceeds 1 MiB.")
            if declared is not None and len(body) + len(chunk) > declared:
                return await reject(400, "Invalid content length.")
            body.extend(chunk)
            if not message.get("more_body", False):
                break
        if declared is not None and declared != len(body):
            return await reject(400, "Invalid content length.")
        return bytes(body)

    async def _forward(self, scope, receive, send, payload):
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": payload, "more_body": False}
            return await receive()
        return await self.app(scope, replay, send)
