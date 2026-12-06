"""Bound prediction bodies before JSON parsing, including streamed requests."""

import asyncio

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_BODY_BYTES = 16384
BODY_TIMEOUT_SECONDS = 10


class PredictionBodyLimit:
    """Buffer only a bounded body for the small JSON prediction contract."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] != "/predict"
        ):
            await self.app(scope, receive, send)
            return

        async def reject(code: int, detail: str) -> None:
            await JSONResponse({"detail": detail}, status_code=code)(
                scope, receive, send
            )

        headers = Headers(scope=scope)
        lengths = headers.getlist("content-length")
        declared = None
        if lengths:
            if (
                len(lengths) != 1
                or not lengths[0].isascii()
                or not lengths[0].isdigit()
                or len(lengths[0]) > 10
            ):
                await reject(400, "Invalid Content-Length")
                return
            declared = int(lengths[0])
            if declared > MAX_BODY_BYTES:
                await reject(413, "Prediction body too large")
                return

        if headers.get("content-encoding", "identity").lower() != "identity":
            await reject(415, "Unsupported content encoding")
            return

        data = bytearray()
        try:
            async with asyncio.timeout(BODY_TIMEOUT_SECONDS):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    if len(data) + len(chunk) > MAX_BODY_BYTES:
                        await reject(413, "Prediction body too large")
                        return
                    data.extend(chunk)
                    if not message.get("more_body", False):
                        break
        except TimeoutError:
            await reject(408, "Prediction body timed out")
            return

        if declared is not None and declared != len(data):
            await reject(400, "Content-Length mismatch")
            return
        sent = False

        async def replay() -> Message:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(data), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
