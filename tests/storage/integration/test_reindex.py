import pytest


URL = "https://example.org/repo"
OTHER = "https://example.org/other"
CHUNK = {"file_path": "src/a.py", "start_line": 1, "end_line": 1, "text": "one\n"}


@pytest.fixture
def writer(store, encoder, database, db, monkeypatch):
    import numpy as np
    import psycopg
    from pgvector.psycopg import register_vector

    # Bind only to the container created for this test session.
    monkeypatch.setenv("DATABASE_URL", psycopg.conninfo.make_conninfo(**database))
    store.psycopg = psycopg
    store.register_vector = register_vector
    encoder.model.encode.side_effect = lambda texts, **kwargs: np.ones(
        (len(texts), 384), dtype=np.float32
    )
    return store


@pytest.fixture
def seeded(db):
    # Seed independently of store_chunks so a failed write cannot mask rollback bugs.
    for url in [URL, OTHER]:
        db.execute("INSERT INTO repos(url) VALUES (%s)", (url,))
        db.execute(
            "INSERT INTO chunks (repo_id, file_path, start_line, end_line, chunk_text, embedding) "
            "SELECT id, 'old.py', 1, 1, 'old', array_fill(1, ARRAY[384])::vector "
            "FROM repos WHERE url = %s",
            (url,),
        )


def files(db, url):
    return db.execute(
        "SELECT c.file_path FROM chunks c JOIN repos r ON c.repo_id = r.id "
        "WHERE r.url = %s ORDER BY c.file_path", (url,)
    ).fetchall()


def test_repeated_indexing_replaces_old_chunks_only_for_target(writer, db, seeded):
    chunks = [CHUNK, {**CHUNK, "file_path": "src/b.py"}]
    for _ in range(2):
        assert writer.store_chunks(URL, chunks) == 2
        assert files(db, URL) == [("src/a.py",), ("src/b.py",)]
        assert files(db, OTHER) == [("old.py",)]
    assert db.execute("SELECT count(*) FROM repos").fetchone() == (2,)


def test_empty_reindex_clears_only_target(writer, db, seeded):
    assert writer.store_chunks(URL, []) == 0
    assert files(db, URL) == []
    assert files(db, OTHER) == [("old.py",)]


def test_encoder_failure_rolls_back_deletion(writer, encoder, db, seeded):
    encoder.model.encode.side_effect = RuntimeError("offline")
    with pytest.raises(RuntimeError, match="offline"):
        writer.store_chunks(URL, [CHUNK])
    assert files(db, URL) == [("old.py",)]
    assert files(db, OTHER) == [("old.py",)]


def test_failed_first_index_leaves_no_repo(writer, encoder, db):
    encoder.model.encode.side_effect = RuntimeError("offline")
    with pytest.raises(RuntimeError, match="offline"):
        writer.store_chunks(URL, [CHUNK])
    assert db.execute("SELECT count(*) FROM repos").fetchone() == (0,)


def test_invalid_second_vector_rolls_back_entire_batch(writer, encoder, db, seeded):
    import numpy as np
    from psycopg import DataError

    encoder.model.encode.side_effect = None
    encoder.model.encode.return_value = [
        np.ones(width, dtype=np.float32) for width in (384, 383)
    ]
    with pytest.raises(DataError, match="dimensions"):
        writer.store_chunks(URL, [CHUNK, {**CHUNK, "file_path": "src/b.py"}])
    assert files(db, URL) == [("old.py",)]
