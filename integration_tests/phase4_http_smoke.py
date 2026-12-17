"""Test actual Java/MySQL -> FastAPI fixture, including account security."""
import json
import time
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPCookieProcessor
from uuid import uuid4

BASE = "http://127.0.0.1:8080"
COOKIES = CookieJar()
OPENER = build_opener(HTTPCookieProcessor(COOKIES))


def request(path, payload=None, *, csrf=True, opener=OPENER, extra_headers=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json", **(extra_headers or {})}
    if payload is not None and csrf:
        token = next((cookie.value for cookie in COOKIES if cookie.name == "XSRF-TOKEN"), "")
        headers["X-XSRF-TOKEN"] = token
    req = Request(BASE + path, data=data, headers=headers)
    try:
        response = opener.open(req, timeout=15)
    except HTTPError as exc:
        response = exc
    with response:
        raw = response.read()
        return response.status, json.loads(raw) if raw else None, response.headers


def new_csrf():
    assert request("/api/auth/csrf")[0] == 204
    assert any(cookie.name == "XSRF-TOKEN" for cookie in COOKIES)


def main():
    for attempt in range(90):
        try:
            if request("/api/ready")[0] == 200:
                break
        except (URLError, TimeoutError):
            pass
        time.sleep(1)
    else:
        raise RuntimeError("Services did not become ready")
    assert request("/api/health")[1]["status"] == "UP"
    assert request("/api/ready")[1]["indexedChunks"] == 188
    assert request("/api/auth/me")[0] == 401
    assert request("/api/chat", {"question": "test"}, csrf=False)[0] == 403
    new_csrf()
    assert request("/api/chat", {"question": "test"})[0] == 401
    email = "ci-" + str(uuid4()) + "@example.test"
    password = "fixture-only-password-123"
    account = {"displayName": "CI learner", "email": email, "password": password}
    code, profile, headers = request("/api/auth/register", account)
    assert code == 201 and profile["email"] == email and "token" not in profile
    assert any("HttpOnly" in cookie and cookie.startswith("HERITAGE_SESSION=") for cookie in headers.get_all("Set-Cookie"))
    assert request("/api/auth/me")[1]["id"] == profile["id"]
    new_csrf()
    assert request("/api/auth/register", account)[0] == 409
    assert request("/api/chat", {"question": "test"}, csrf=False)[0] == 403
    assert request("/api/auth/logout", {}, csrf=False)[0] == 403
    code, body, headers = request("/api/chat", {"question": "Borra Caves", "topK": 5})
    assert code == 200 and body["status"] == "success", (code, body)
    assert body["requestId"] == headers["X-Request-ID"]
    assert body["sources"][0]["sourceNumber"] == 1
    assert body["sources"][0]["sourcePublisher"] == "Fixture publisher"
    assert "retrievedChunks" not in body
    code, body, _ = request("/api/chat", {"question": "బొర్రా గుహలు", "language": "telugu"})
    assert code == 200 and body["answerLanguage"] == "telugu" and "పరీక్ష" in body["answer"], body
    code, body, _ = request("/api/chat", {"question": "fixture-insufficient"})
    assert code == 200 and body["status"] == "insufficient_evidence" and body["sources"] == [], body
    assert request("/api/chat", {"question": " ", "topK": 99})[0] == 400
    code, body, _ = request("/api/chat", {"question": "fixture-busy"})
    assert code == 503 and body["code"] == "RAG_UNAVAILABLE", body
    assert "/api/chat" in request("/v3/api-docs")[1]["paths"]
    old_token = next(cookie.value for cookie in COOKIES if cookie.name == "HERITAGE_SESSION")
    assert request("/api/auth/logout", {})[0] == 204
    assert request("/api/auth/me")[0] == 401
    assert request("/api/auth/me", opener=build_opener(), extra_headers={"Cookie": "HERITAGE_SESSION=" + old_token})[0] == 401
    new_csrf()
    assert request("/api/auth/login", {"email": email, "password": "wrong-password"})[0] == 401
    assert request("/api/auth/login", {"email": email, "password": password})[0] == 200
    assert request("/api/auth/me")[1]["id"] == profile["id"]
    print("PASS: MySQL account authentication, CSRF, JWT revocation, and Spring Boot -> FastAPI fixture HTTP.")


if __name__ == "__main__":
    main()
