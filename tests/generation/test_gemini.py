"""Exercise the installed SDK without sending repository data or spending credits."""

import json
import sys
from types import ModuleType
from unittest.mock import Mock

import pytest

from generation.answer import answer, get_client
from models import RetrievedChunk


def test_gemini_chat_request_over_mock_http(monkeypatch):
    openai = pytest.importorskip("openai")
    try:
        import httpx2 as httpx
    except ImportError:
        import httpx

    source = RetrievedChunk(file_path="app.py", start_line=1, end_line=1,
                            text="port = 8000", distance=0.1)
    search = ModuleType("retrieval.vector_search")
    search.retrieve = Mock(return_value=[source])
    monkeypatch.setitem(sys.modules, search.__name__, search)
    monkeypatch.setenv("GEMINI_API_KEY", "offline-test")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://unused.invalid/")
    reply = "Port 8000 [app.py:1-1]."

    def respond(request):
        assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        assert request.headers["authorization"] == "Bearer offline-test"
        body = json.loads(request.content)
        assert body["model"] == "gemini-3.1-flash-lite"
        assert source.text in body["messages"][1]["content"]
        return httpx.Response(200, request=request, json={
            "id": "offline", "object": "chat.completion", "created": 1, "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": reply}}],
        })

    sdk = openai.OpenAI
    get_client.cache_clear()
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(openai, "OpenAI", lambda **kw: sdk(http_client=client, **kw))
        try:
            result = answer("https://github.com/team/project", "Which port?")
            assert result == {"answer": reply, "sources": [source]}
        finally:
            get_client.cache_clear()
