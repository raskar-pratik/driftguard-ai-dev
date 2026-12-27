"""Bounded local-demo API requests. No claim of internet-facing production readiness."""
from __future__ import annotations

import hmac
import os

from starlette.responses import JSONResponse

MAX_PREDICTION_BYTES = 64 * 1024


class ApiBoundary:
    """Limit prediction bodies (including chunked requests) and optionally authenticate /v1."""

    def __init__(self, app):
        self.app = app
        self.api_key = os.environ.get("DRIFTGUARD_API_KEY", "")
        if self.api_key and (len(self.api_key) < 32 or not self.api_key.isascii()):
            raise ValueError("DRIFTGUARD_API_KEY must be at least 32 ASCII characters")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secured_send(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers += [
                    (b"x-content-type-options", b"nosniff"),
                    (b"cache-control", b"no-store"),
                    (b"referrer-policy", b"no-referrer"),
                ]
                message = {**message, "headers": headers}
            await send(message)

        async def reject(status, code, message):
            response = JSONResponse({"detail": {"error": {"code": code, "message": message}}}, status)
            await response(scope, receive, secured_send)

        headers = scope.get("headers", [])
        if scope["path"].startswith("/v1/") and self.api_key:
            credentials = [v for k, v in headers if k == b"authorization"]
            if len(credentials) != 1 or not hmac.compare_digest(
                credentials[0], ("Bearer " + self.api_key).encode("ascii")
            ):
                await reject(401, "unauthorized", "Bearer credential required")
                return

        if scope["path"] == "/v1/predictions" and scope["method"] == "POST":
            lengths = [v for k, v in headers if k == b"content-length"]
            try:
                length = int(lengths[0]) if lengths else None
                if len(lengths) > 1 or (length is not None and length < 0):
                    raise ValueError
            except ValueError:
                await reject(400, "invalid_length", "Invalid content length")
                return
            if length is not None and length > MAX_PREDICTION_BYTES:
                await reject(413, "body_too_large", "Prediction body exceeds 64 KiB")
                return
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > MAX_PREDICTION_BYTES:
                    await reject(413, "body_too_large", "Prediction body exceeds 64 KiB")
                    return
                body.extend(chunk)
                if not message.get("more_body"):
                    break
            sent = False

            async def bounded_receive():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await receive()

            await self.app(scope, bounded_receive, secured_send)
            return
        await self.app(scope, receive, secured_send)
