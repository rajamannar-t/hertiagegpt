"""Test actual network exchange between Spring Boot and a test-only FastAPI fixture."""
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8080"


def request(path, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    try:
        response = urlopen(req, timeout=10)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.load(response), response.headers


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
    print("PASS: Spring Boot -> FastAPI HTTP contract (fixture, not live Groq).")


if __name__ == "__main__":
    main()
