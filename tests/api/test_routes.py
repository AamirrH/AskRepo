from pathlib import Path
import subprocess
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

import main
from ingestion import ingest
from models import RetrievedChunk


URL = "https://github.com/team/lib.js"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173,https://ui.example,*")
    monkeypatch.setattr(main, "indexed_count", Mock(return_value=0))
    monkeypatch.setattr(main, "index_repo", Mock(return_value=8))
    monkeypatch.setattr(main, "answer", Mock(return_value={"answer": "", "sources": []}))
    with TestClient(main.app) as session:
        yield session


def test_health_and_cors(client):
    assert client.get("/health").json() == {"status": "ok"}
    for origin in ["https://ui.example", "http://localhost:5173", "https://evil.example"]:
        headers = client.get("/health", headers={"Origin": origin}).headers
        assert headers.get("access-control-allow-origin") == (None if "evil" in origin else origin)


@pytest.mark.parametrize("url", [
    "http://github.com/a/b", "https://github.com.evil.com/a/b",
    "https://github.com@169.254.169.254/a/b", "https://169.254.169.254/a/b",
    "https://example.org/a/b", URL + "/tree/main", URL + "?x", URL + "#ref",
    "https://github.com/a/..", "https://github.com/a/%2f", "https://github.com/a",
])
def test_rejects_bad_urls(client, url):
    assert client.post("/repos", json={"repo_url": url}).status_code == 422
    assert client.post("/ask", json={"repo_url": url, "question": "why"}).status_code == 422
    main.index_repo.assert_not_called()
    main.answer.assert_not_called()


@pytest.mark.parametrize("question,k", [("ab", 1), ("   ", 2), ("x"*501, 1), ("why", 0), ("why", 21)])
def test_invalid_question_or_limit(client, question, k):
    response = client.post("/ask", json=dict(repo_url=URL, question=question, k=k))
    assert response.status_code == 422
    main.answer.assert_not_called()


@pytest.mark.parametrize("suffix", ["", "/", ".git", ".git/"])
def test_create_skip_and_reindex(client, suffix):
    body = {"repo_url": URL + suffix}
    first = client.post("/repos", json=body)
    assert first.status_code == 201
    assert first.json() == dict(repo_url=URL, chunks_indexed=8, already_indexed=False)
    main.indexed_count.return_value = 7
    repeat = client.post("/repos", json=body)
    assert repeat.status_code == 200
    assert repeat.json() == dict(repo_url=URL, chunks_indexed=7, already_indexed=True)
    main.index_repo.assert_called_once_with(URL)
    assert client.post("/repos", json={**body, "reindex": True}).status_code == 201
    assert main.index_repo.call_count == 2


@pytest.mark.parametrize("error", [
    subprocess.CalledProcessError(1, "private"), subprocess.TimeoutExpired("private", 120),
    ingest.IndexLimitError("Too many chunks"),
])
def test_index_error(client, error):
    main.index_repo.side_effect = error
    result = client.post("/repos", json={"repo_url": URL})
    assert result.status_code == 400
    assert result.json()["detail"] and "private" not in result.text


@pytest.mark.parametrize("limit", ["MAX_FILES", "MAX_CHUNKS"])
def test_index_limits_before_storage(monkeypatch, limit):
    def clone(url, dest):
        root = Path(dest)
        root.mkdir()
        for name in ["a.py", "b.py"]:
            (root/name).write_bytes(b"content")
        return root

    monkeypatch.setattr(ingest, "clone_url", clone)
    monkeypatch.setattr(ingest, limit, 1)
    with pytest.raises(ingest.IndexLimitError, match="limit of 1"):
        ingest.index_repo(URL)


def test_not_indexed(client):
    result = client.post("/ask", json=dict(repo_url=URL, question="why"))
    assert result.status_code == 404
    assert result.json() == {"detail": "repo not indexed yet"}
    main.answer.assert_called_once_with(URL, "why", 5)


@pytest.mark.parametrize("text,verified,total,missing", [
    ("Here [app.py:1-2]", 1, 1, False),
    ("See [app.py:1-2] [app.py:1-3]", 1, 2, False),
    ("  I couldn't find this in the repository.", 0, 0, True),
])
def test_answer(client, text, verified, total, missing):
    source = RetrievedChunk(file_path="app.py", start_line=1, end_line=2, text="hi", distance=0.1)
    main.answer.return_value = dict(answer=text, sources=[source])
    result = client.post("/ask", json=dict(repo_url=URL+".git/", question="x"*500, k=20))
    main.answer.assert_called_once_with(URL, "x"*500, 20)
    assert result.status_code == 200
    assert result.json() == dict(answer=text, sources=[source.model_dump()],
                                 citations=dict(verified=verified, total=total), not_found=missing)
