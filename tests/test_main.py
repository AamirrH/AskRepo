import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest

import main


URL = "https://github.com/team/project"


@pytest.fixture
def cli(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf"))
    monkeypatch.setenv("DATABASE_URL", "offline-db")
    monkeypatch.setenv("GEMINI_API_KEY", "offline-test")
    store = ModuleType("storage.store")
    store.store_chunks = Mock(return_value=1)
    monkeypatch.setitem(sys.modules, "storage.store", store)
    return store


@pytest.mark.parametrize("args", [
    [URL, "  "], [URL, "q", "-k", "0"], [URL, "q", "-k", "-2"],
    ["file:///local", "q"], ["https://github.com/owner", "q"],
    ["https://github.com/team/../", "q"], ["https://example.org/user/project", "q"],
])
def test_invalid_input_stops_before_clone(args, monkeypatch):
    clone = Mock()
    monkeypatch.setattr("ingestion.ingest.clone_url", clone)
    with pytest.raises(SystemExit) as error:
        main.main(args)
    assert error.value.code == 2
    clone.assert_not_called()


def test_interactive_mode_normalizes_url_and_passes_question(monkeypatch):
    inputs = iter([URL + ".git/", "  What does it do? "])
    monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))
    args = main.parse_inputs([])
    assert (args.url, args.question, args.top_k) == (URL, "What does it do?", 5)


def test_missing_key_stops_before_indexing(cli, monkeypatch, capsys):
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.setattr(main, "index_repo", Mock())
    assert main.main([URL, "question"]) == 1
    assert "GEMINI_API_KEY" in capsys.readouterr().err
    main.index_repo.assert_not_called()


@pytest.mark.parametrize("include_source", [True, False])
def test_late_nul_never_reaches_storage(cli, monkeypatch, include_source):
    def clone(url, dest):
        root = Path(dest)
        root.mkdir()
        (root / "fixture.txt").write_bytes(b"header\n" * 200 + b"\x00")
        if include_source:
            (root / "app.py").write_bytes(b"print(42)\n")
        return root

    monkeypatch.setattr("ingestion.ingest.clone_url", clone)
    assert main.index_repo(URL) == int(include_source)
    if include_source:
        cli.store_chunks.assert_called_once_with(URL, [
            {"file_path": "app.py", "start_line": 1, "end_line": 1, "text": "print(42)\n"}
        ])
    else:
        cli.store_chunks.assert_not_called()


def test_empty_checkout_never_replaces_index(cli, monkeypatch, tmp_path):
    def clone(url, dest):
        root = Path(dest)
        root.mkdir()
        (root / "blank.py").write_bytes(b" \n")
        (root / "image.png").write_bytes(b"image")
        return root

    monkeypatch.setattr("ingestion.ingest.clone_url", clone)
    assert main.main([URL, "question", "--search-only"]) == 1
    cli.store_chunks.assert_not_called()
    assert not list(tmp_path.rglob("blank.py"))


def test_search_only_needs_no_key_or_provider(cli, monkeypatch, capsys):
    monkeypatch.delenv("GEMINI_API_KEY")
    search = ModuleType("retrieval.vector_search")
    search.retrieve = Mock(return_value=[])
    monkeypatch.setitem(sys.modules, "retrieval.vector_search", search)
    monkeypatch.setattr(main, "answer", Mock())
    assert main.main([URL, "q", "--reuse-index", "--search-only", "-k", "3"]) == 1
    search.retrieve.assert_called_once_with(URL, "q", 3)
    main.answer.assert_not_called()
    cli.store_chunks.assert_not_called()
    assert "No matches" in capsys.readouterr().err


def test_private_error_details_stay_out_of_cli_output(cli, monkeypatch, capsys):
    monkeypatch.setattr(main, "answer", Mock(side_effect=ConnectionError("private details")))
    assert main.main([URL, "q", "--reuse-index"]) == 1
    error = capsys.readouterr().err
    assert "ConnectionError" in error
    assert "private details" not in error
