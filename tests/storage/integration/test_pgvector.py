import pytest


def insert(db, repo_id, vector):
    db.execute(
        "INSERT INTO chunks (repo_id, file_path, start_line, end_line, chunk_text, embedding) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (repo_id, "src/世界.py", 41, 42, "print('hello')\npass\n", vector),
    )


def test_schema_can_be_applied_twice(db, repo_id, schema_sql):
    db.execute(schema_sql)
    assert db.execute("SELECT id FROM repos").fetchall() == [(repo_id,)]


def test_url_uniqueness(db, repo_id):
    from psycopg.errors import UniqueViolation

    with pytest.raises(UniqueViolation):
        db.execute("INSERT INTO repos(url) VALUES ('sample')")


def test_unknown_repository_is_rejected(db):
    from psycopg.errors import ForeignKeyViolation

    with pytest.raises(ForeignKeyViolation):
        insert(db, 999, None)


def test_delete_cascades_only_to_owned_chunks(db, repo_id):
    other = db.execute("INSERT INTO repos(url) VALUES ('other') RETURNING id").fetchone()[0]
    for owner in [repo_id, other, repo_id]:
        insert(db, owner, None)
    db.execute("DELETE FROM repos WHERE id = %s", (repo_id,))
    assert db.execute("SELECT repo_id FROM chunks").fetchall() == [(other,)]


def test_numpy_round_trip_preserves_source_metadata(db, repo_id):
    import numpy as np

    vector = np.linspace(-1, 1, 384, dtype=np.float32)
    insert(db, repo_id, vector)
    row = db.execute(
        "SELECT file_path, start_line, end_line, chunk_text, vector_dims(embedding), "
        "embedding FROM chunks"
    ).fetchone()
    assert row[:5] == ("src/世界.py", 41, 42, "print('hello')\npass\n", 384)
    values = row[5].to_numpy() if hasattr(row[5], "to_numpy") else row[5]
    np.testing.assert_array_equal(values, vector)


@pytest.mark.parametrize("width", [1, 383, 385, 768])
def test_wrong_dimensions_are_rejected(db, repo_id, width):
    import numpy as np
    from psycopg import DataError

    with pytest.raises(DataError, match="dimensions"):
        insert(db, repo_id, np.ones(width, dtype=np.float32))
    assert db.execute("SELECT count(*) FROM chunks").fetchone() == (0,)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_vectors_are_rejected(db, repo_id, value):
    import numpy as np
    from psycopg import DataError

    with pytest.raises(DataError):
        insert(db, repo_id, np.full(384, value, dtype=np.float32))


@pytest.mark.parametrize(
    "coordinates, expected", [((1, 0), 0), ((3, 0), 0), ((0, 1), 1), ((-1, 0), 2)]
)
def test_cosine_distance_for_known_directions(db, coordinates, expected):
    import numpy as np

    left, right = np.zeros((2, 384), dtype=np.float32)
    left[0] = 1
    right[:2] = coordinates
    distance = db.execute("SELECT %s <=> %s", (left, right)).fetchone()[0]
    assert distance == pytest.approx(expected)
