"""Bound actual HTTP request bytes before application JSON parsing."""
import json


class BoundedRequestBody:
    def __init__(self, app, max_bytes=1048576):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        lengths = [v for k, v in scope.get("headers", []) if k.lower() == b"content-length"]
        async def reject(status, detail):
            body = json.dumps({"detail": detail}).encode("utf-8")
            await send({"type": "http.response.start", "status": status,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode()),
                                    (b"cache-control", b"no-store"),
                                    (b"x-content-type-options", b"nosniff")]})
            await send({"type": "http.response.body", "body": body})
        if len(lengths) > 1 or (lengths and (
                not lengths[0].isdigit() or len(lengths[0]) > 20)):
            return await reject(400, "Invalid content length.")
        declared = int(lengths[0]) if lengths else None
        if declared is not None and declared > self.max_bytes:
            return await reject(413, "Request exceeds 1 MiB.")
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
            body.extend(chunk)
            if not message.get("more_body", False):
                break
        if declared is not None and declared != len(body):
            return await reject(400, "Invalid content length.")
        payload = bytes(body)
        del body
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": payload, "more_body": False}
            return await receive()
        return await self.app(scope, replay, send)
