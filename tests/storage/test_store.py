from copy import deepcopy
from unittest.mock import MagicMock

import pytest

from ingestion.ingest import chunk_files
from models import Chunk


URL = "https://example.org/owner/repo"


@pytest.fixture
def db(store):
    conn = MagicMock()
    conn.__enter__.return_value = conn
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (73,)
    store.psycopg.connect = MagicMock(return_value=conn)
    return conn, cursor


@pytest.fixture
def chunks():
    return [
        Chunk(file_path=path, start_line=start, end_line=start, text=text).model_dump()
        for path, start, text in [
            ("src/a.py", 1, "print('ä¸–ç•Œ')\n"),
            ("src/a.py", 41, "x = '%s'\n"),
            ("tests/a.py", 1, "print('ä¸–ç•Œ')\n"),
        ]
    ]


def test_store_preserves_each_citation_and_vector_pair(store, encoder, db, chunks):
    conn, cursor = db
    original = deepcopy(chunks)
    vectors = [[float(i)] * 384 for i in range(len(chunks))]
    encoder.model.encode.return_value = vectors

    assert store.store_chunks(URL, chunks) == 3

    assert chunks == original
    store.psycopg.connect.assert_called_once_with("test-only")
    store.register_vector.assert_called_once_with(conn)
    assert encoder.model.encode.call_args.args[0] == [c["text"] for c in original]
    cursor.executemany.assert_called_once()
    statement, rows = cursor.executemany.call_args.args
    assert statement.count("%s") == 6
    assert list(rows) == [
        (73, c["file_path"], c["start_line"], c["end_line"], c["text"], vector)
        for c, vector in zip(original, vectors, strict=True)
    ]
    conn.commit.assert_called_once_with()


def test_reindex_uses_returned_repo_id_and_bound_parameters(store, encoder, db, chunks):
    _, cursor = db
    url = URL + "'s fork"
    encoder.model.encode.return_value = [[0.5] * 384] * len(chunks)
    store.store_chunks(url, chunks)

    upsert, delete = cursor.execute.call_args_list
    assert url not in upsert.args[0]
    assert upsert.args[1] == (url,)
    assert "on conflict" in upsert.args[0].lower()
    assert "returning id" in upsert.args[0].lower()
    assert "delete from chunks where repo_id = %s" in delete.args[0].lower()
    assert delete.args[1] == (73,)


def test_real_chunker_output_reaches_bulk_insert(tmp_path, store, encoder, db):
    _, cursor = db
    path = tmp_path / "source.py"
    path.write_bytes(b"line\n" * 120)
    chunks = chunk_files(path, path.relative_to(tmp_path))
    encoder.model.encode.return_value = [[0.1] * 384] * 3

    assert store.store_chunks(URL, chunks) == 3
    rows = cursor.executemany.call_args.args[1]
    assert [row[1:4] for row in rows] == [
        ("source.py", 1, 50), ("source.py", 41, 90), ("source.py", 81, 120)
    ]


@pytest.mark.parametrize(
    "stage", ["connect", "register", "execute", "fetchone", "encode", "executemany", "commit"]
)
def test_failures_do_not_report_success(store, encoder, db, chunks, stage):
    conn, cursor = db
    encoder.model.encode.return_value = [[0.5] * 384] * len(chunks)
    operation = {
        "connect": store.psycopg.connect,
        "register": store.register_vector,
        "execute": cursor.execute,
        "fetchone": cursor.fetchone,
        "encode": encoder.model.encode,
        "executemany": cursor.executemany,
        "commit": conn.commit,
    }[stage]
    error = RuntimeError(stage)
    operation.side_effect = error

    with pytest.raises(RuntimeError) as caught:
        store.store_chunks(URL, chunks)
    assert caught.value is error
    if stage != "commit":
        conn.commit.assert_not_called()
    if stage != "connect":
        assert conn.__exit__.call_args.args[1] is error


@pytest.mark.parametrize("missing", ["file_path", "start_line", "end_line", "text"])
def test_missing_chunk_fields_abort_before_bulk_insert(store, encoder, db, chunks, missing):
    conn, cursor = db
    del chunks[-1][missing]
    encoder.model.encode.return_value = [[0.5] * 384] * len(chunks)
    with pytest.raises(KeyError, match=missing):
        store.store_chunks(URL, chunks)
    cursor.executemany.assert_not_called()
    conn.commit.assert_not_called()
