"""Exercise real chunking, storage, vector search and answering with offline models."""
from importlib import import_module
from pathlib import Path
import sys

import pytest

from generation.answer import answer
from generation.prompt import NOT_FOUND
from generation.response import InvalidAnswerError
from ingestion.ingest import chunk_files, walk_repo


URL = "https://example.org/repo"
QUESTION = "Where is the handler?"


@pytest.fixture
def index(db, database, encoder, monkeypatch, sdk):
    import numpy as np
    import psycopg
    import retrieval
    import storage

    monkeypatch.setenv("DATABASE_URL", psycopg.conninfo.make_conninfo(**database))

    def encode(texts, **kwargs):
        # First axis is the question direction. Only windows with the handler align.
        matrix = np.zeros((len(texts), 384), dtype=np.float32)
        for i, text in enumerate(texts):
            axis = 0 if text == QUESTION or "def handler" in text else 1
            matrix[i, axis] = 1
        return matrix

    encoder.model.encode.side_effect = encode
    writer = import_module("storage.store")
    search = import_module("retrieval.vector_search")
    try:
        assert search.embed is writer.embed
        yield writer.store_chunks
    finally:
        sys.modules.pop(search.__name__)
        sys.modules.pop(writer.__name__)
        del retrieval.vector_search
        del storage.store


def chunk(path, text="def handler(): pass"):
    return dict(file_path=path, start_line=1, end_line=1, text=text)


def test_walk_to_cited_answer_with_overlapping_windows(tmp_path, index, sdk):
    lines = [f"# line {i}\n" for i in range(1, 121)]
    lines[64] = "def handler(): pass\n"
    (tmp_path / "app.py").write_text("".join(lines), encoding="utf-8")
    (tmp_path / "binary.txt").write_bytes(b"\0def handler")
    indexed, _ = walk_repo(tmp_path)
    assert indexed == [(Path("app.py"), "ok")]
    rel = indexed[0][0]
    assert index(URL, chunk_files(tmp_path / rel, rel)) == 3

    sdk.reply("The handler is in [app.py:41-90].")
    result = answer(URL, QUESTION, k=1)
    hit, = result["sources"]
    assert hit.text == "".join(lines[40:90])
    assert hit.distance == pytest.approx(0)
    assert result["answer"] == "The handler is in [app.py:41-90]."
    prompt = sdk.create.call_args.kwargs["messages"][1]["content"]
    assert prompt == f"<context>\n[app.py:41-90]\n{hit.text}\n</context>\n\nQuestion: {QUESTION}"


def test_repository_filter_excludes_better_match_from_prompt(index, sdk):
    index(URL, [chunk("public.py", "pass")])
    index(URL + "-fork", [chunk("foreign.py")])
    sdk.reply(NOT_FOUND)
    result = answer(URL, QUESTION)
    assert result["answer"] == NOT_FOUND
    assert [hit.file_path for hit in result["sources"]] == ["public.py"]
    prompt = sdk.create.call_args.kwargs["messages"][1]["content"]
    assert "[public.py:1-1]" in prompt
    assert "foreign.py" not in prompt
    assert "def handler" not in prompt


def test_retrieval_rank_is_preserved_in_model_context(index, sdk):
    index(URL, [chunk("other.py", "pass"), chunk("app.py")])
    sdk.reply("See [app.py:1-1] and [other.py:1-1].")
    result = answer(URL, QUESTION, k=2)
    assert [hit.file_path for hit in result["sources"]] == ["app.py", "other.py"]
    prompt = sdk.create.call_args.kwargs["messages"][1]["content"]
    assert prompt.index("[app.py:1-1]") < prompt.index("[other.py:1-1]")


@pytest.mark.parametrize("case", ["unknown", "cleared", "zero-limit"])
def test_no_evidence_never_contacts_provider(index, sdk, case):
    index(URL, [chunk("app.py")])
    if case == "cleared":
        index(URL, [])
    target = URL + "-missing" if case == "unknown" else URL
    result = answer(target, QUESTION, k=0 if case == "zero-limit" else 5)
    assert result == {"answer": "No indexed content found for this repo.", "sources": []}
    sdk.client.assert_not_called()


def test_reindex_rejects_citations_from_previous_revision(index, sdk):
    index(URL, [chunk("old.py")])
    sdk.reply("See [old.py:1-1].")
    assert answer(URL, QUESTION)["sources"][0].file_path == "old.py"

    index(URL, [chunk("new.py")])
    with pytest.raises(InvalidAnswerError, match="unknown source"):
        answer(URL, QUESTION)
    sdk.reply("See [new.py:1-1].")
    result = answer(URL, QUESTION)
    assert result["sources"][0].file_path == "new.py"


def test_bad_citation_from_another_repo_is_rejected(index, sdk):
    index(URL, [chunk("local.py")])
    index(URL + "-fork", [chunk("foreign.py")])
    sdk.reply("See [local.py:1-1] and [foreign.py:1-1].")
    with pytest.raises(InvalidAnswerError, match="unknown source"):
        answer(URL, QUESTION)


def test_provider_failure_leaves_index_available_for_retry(index, sdk):
    index(URL, [chunk("app.py")])
    sdk.create.side_effect = TimeoutError("offline")
    with pytest.raises(TimeoutError):
        answer(URL, QUESTION)
    sdk.create.side_effect = None
    sdk.reply("See [app.py:1-1].")
    assert answer(URL, QUESTION)["answer"] == "See [app.py:1-1]."


def test_cli_indexes_then_reuses_the_same_repository(index, sdk, monkeypatch, tmp_path, capsys):
    import main

    url = "https://github.com/example/fixture"
    clones = []

    def clone(repo_url, destination):
        clones.append(repo_url)
        checkout = Path(destination)
        checkout.mkdir()
        (checkout / "app.py").write_bytes(b"def handler(): pass\n")
        (checkout / "other.py").write_bytes(b"pass\n")
        return checkout

    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr("ingestion.ingest.clone_url", clone)
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    sdk.reply("See [app.py:1-1].")
    assert main.main([url + ".git", QUESTION, "-k", "1"]) == 0
    output = capsys.readouterr().out
    assert "Stored 2 chunks." in output
    assert "See [app.py:1-1]." in output
    assert "other.py" not in output

    assert main.main([url, QUESTION, "--reuse-index", "--search-only"]) == 0
    output = capsys.readouterr().out
    assert "1. app.py:1-1" in output
    assert "def handler(): pass" in output
    assert "2. other.py:1-1" in output
    assert clones == [url]
    sdk.create.assert_called_once()
