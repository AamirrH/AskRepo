import runpy
import sys
from importlib import import_module
from types import ModuleType
from unittest.mock import MagicMock, Mock

import pytest
from pydantic import ValidationError

from models import RetrievedChunk


URL = "https://example.org/user/repo"
QUESTION = "  Where is café defined?\n"
ROW = ("src/app.py", 41, 90, "def café():\n    pass\n", 0.125)


@pytest.fixture
def connection(monkeypatch, encoder):
    driver = ModuleType("psycopg")
    driver.connect = MagicMock()
    adapter = ModuleType("pgvector.psycopg")
    adapter.register_vector = Mock()
    monkeypatch.setenv("DATABASE_URL", "test-only")
    monkeypatch.setitem(sys.modules, "psycopg", driver)
    monkeypatch.setitem(sys.modules, "pgvector.psycopg", adapter)
    encoder.model.encode.return_value = [[0.25] * 384]
    conn = driver.connect.return_value.__enter__.return_value
    conn.execute.return_value.fetchall.return_value = [ROW]
    return conn


@pytest.fixture
def search(connection):
    import retrieval

    module = import_module("retrieval.vector_search")
    try:
        yield module
    finally:
        # Avoid leaking mocked drivers into the database tests.
        sys.modules.pop(module.__name__)
        del retrieval.vector_search


def test_default_search_uses_shared_encoder_and_bound_parameters(search, connection, encoder):
    chunks = search.retrieve(URL, QUESTION)

    assert search.embed is encoder.embed
    encoder.model.encode.assert_called_once_with(
        [QUESTION], batch_size=64, show_progress_bar=True
    )
    search.psycopg.connect.assert_called_once_with("test-only")
    search.register_vector.assert_called_once_with(connection)
    vector = encoder.model.encode.return_value[0]
    connection.execute.assert_called_once_with(search.QUERY, (vector, URL, 5))
    assert chunks == [RetrievedChunk(
        file_path="src/app.py", start_line=41, end_line=90,
        text="def café():\n    pass\n", distance=0.125,
    )]


def test_every_connection_registers_vectors(search, connection):
    for _ in range(2):
        search.retrieve(URL, QUESTION)
    assert search.register_vector.call_count == 2
    assert search.psycopg.connect.return_value.__exit__.call_count == 2


@pytest.mark.parametrize("k", [0, 1, 3, 100])
def test_custom_limit_and_literal_url(search, connection, k):
    url = URL + "'s fork"
    search.retrieve(url, QUESTION, k=k)
    sql, params = connection.execute.call_args.args
    assert url not in sql
    assert params[1:] == (url, k)


def test_no_rows_returns_empty_list(search, connection):
    connection.execute.return_value.fetchall.return_value = []
    assert search.retrieve(URL, QUESTION) == []


@pytest.mark.parametrize("start,end", [(0, 1), (-1, 5), (42, 41)])
def test_invalid_database_citations_are_rejected(search, connection, start, end):
    connection.execute.return_value.fetchall.return_value = [
        ("bad.py", start, end, "bad", 0.0)
    ]
    with pytest.raises(ValidationError):
        search.retrieve(URL, QUESTION)


@pytest.mark.parametrize("stage", ["encode", "connect", "register", "execute", "fetch"])
def test_failures_are_distinct_from_no_matches(search, connection, encoder, stage):
    operation = {
        "encode": encoder.model.encode,
        "connect": search.psycopg.connect,
        "register": search.register_vector,
        "execute": connection.execute,
        "fetch": connection.execute.return_value.fetchall,
    }[stage]
    error = RuntimeError(stage)
    operation.side_effect = error
    with pytest.raises(RuntimeError) as caught:
        search.retrieve(URL, QUESTION)
    assert caught.value is error
    if stage == "encode":
        search.psycopg.connect.assert_not_called()
    if stage in {"register", "execute", "fetch"}:
        assert search.psycopg.connect.return_value.__exit__.call_args.args[1] is error


def test_cli_prints_ranked_citations(connection, monkeypatch, capsys):
    connection.execute.return_value.fetchall.return_value = [
        ROW, ("lib/helper.py", 1, 1, "helper", 0.45678)
    ]
    monkeypatch.setattr(sys, "argv", ["vector_search", URL, QUESTION])
    runpy.run_module("retrieval.vector_search", run_name="__main__")
    assert capsys.readouterr().out.splitlines() == [
        "1. src/app.py:41-90  distance=0.125",
        "2. lib/helper.py:1-1  distance=0.457",
    ]
