import os
import hmac
import secrets
import time

from collections import deque
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from starlette.requests import Request
from starlette.responses import (
    HTMLResponse, JSONResponse, RedirectResponse,
    PlainTextResponse, Response
)

COOKIE = "scanit_demo_session"
SESSION_SECONDS = 8 * 60 * 60
LOGIN_HTML = Path(__file__).with_name("demo_login.html")


class DemoGate:
    def __init__(self, app):
        self.app = app
        self.sessions = {}
        self.failures = deque()

    def login_page(self, error="", status=200):
        return HTMLResponse(
            LOGIN_HTML.read_text(encoding="utf-8").replace("__ERROR__", error),
            status_code=status,
            headers={
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY"
            }
        )

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        path = scope["path"]
        method = request.method
        now = time.monotonic()

        async def secure_send(message):
            if message["type"] == "http.response.start":
                headers = [
                    (k, v) for k, v in message["headers"]
                    if k.lower() != b"cache-control"
                ]
                headers.append((b"cache-control", b"no-store"))
                message["headers"] = headers
            await send(message)

        async def reply(response):
            await response(scope, receive, secure_send)

        if method in ("GET", "HEAD") and path in (
            "/health", "/icon.svg", "/manifest.webmanifest", "/sw.js"
        ):
            await self.app(scope, receive, secure_send)
            return

        password = os.getenv("SCANIT_DEMO_PASSWORD", "")
        if not password:
            await reply(PlainTextResponse(
                "Demo access is not configured.", status_code=503
            ))
            return

        secure = (
            os.getenv("SCANIT_SECURE_COOKIE", "") == "1"
            or request.url.scheme == "https"
        )

        if method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            host = request.headers.get("host", "")
            if (
                request.headers.get("sec-fetch-site") == "cross-site"
                or (origin and urlsplit(origin).netloc.lower() != host.lower())
            ):
                await reply(PlainTextResponse("Forbidden", status_code=403))
                return

        token = request.cookies.get(COOKIE, "")
        valid = bool(token and self.sessions.get(token, 0) > now)

        if path == "/auth/login" and method == "POST":
            while self.failures and self.failures[0] <= now - 60:
                self.failures.popleft()

            if len(self.failures) >= 12:
                await reply(self.login_page(
                    "Too many attempts. Try again in one minute.", 429
                ))
                return

            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 4096:
                    await reply(PlainTextResponse(
                        "Request too large", status_code=413
                    ))
                    return

            fields = parse_qs(body.decode("utf-8", errors="replace"))
            username = fields.get("username", [""])[0]
            supplied = fields.get("password", [""])[0]

            correct = hmac.compare_digest(
                (username + ":" + supplied).encode("utf-8"),
                ("scanit:" + password).encode("utf-8")
            )

            if not correct:
                self.failures.append(now)
                await reply(self.login_page(
                    "Incorrect username or password.", 401
                ))
                return

            self.sessions = {
                k: v for k, v in self.sessions.items() if v > now
            }

            self.sessions.pop(token, None)

            if len(self.sessions) >= 128:
                self.sessions.pop(next(iter(self.sessions)))

            token = secrets.token_urlsafe(32)
            self.sessions[token] = now + SESSION_SECONDS

            response = RedirectResponse("/", status_code=303)
            response.set_cookie(
                COOKIE, token,
                max_age=SESSION_SECONDS,
                httponly=True,
                secure=secure,
                samesite="strict",
                path="/"
            )
            await reply(response)
            return

        if path == "/auth/logout" and method == "POST":
            self.sessions.pop(token, None)
            response = RedirectResponse("/", status_code=303)
            response.delete_cookie(
                COOKIE, path="/", secure=secure,
                httponly=True, samesite="strict"
            )
            await reply(response)
            return

        if not valid:
            if path == "/" and method == "GET":
                await reply(self.login_page())
            else:
                await reply(JSONResponse(
                    {"detail": "Session expired. Please sign in again."},
                    status_code=401
                ))
            return

        if path == "/auth/session" and method == "GET":
            await reply(Response(status_code=204))
            return

        await self.app(scope, receive, secure_send)
