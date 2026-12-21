from pathlib import Path

import pytest

from ingestion.ingest import chunk_files, walk_repo
from models import Chunk


def test_chunk_ranges_match_source_lines(tmp_path: Path):
    relative_path = Path("sample.py")
    source = tmp_path / relative_path
    lines = [f"line {number}\n" for number in range(1, 121)]
    source.write_text("".join(lines), encoding="utf-8")

    rows = chunk_files(source, relative_path, size=50, overlap=10)
    chunks = [Chunk.model_validate(row) for row in rows]

    assert [(chunk.start_line, chunk.end_line) for chunk in chunks] == [
        (1, 50),
        (41, 90),
        (81, 120),
    ]
    for chunk in chunks:
        assert chunk.file_path == "sample.py"
        assert chunk.text == "".join(lines[chunk.start_line - 1 : chunk.end_line])


@pytest.mark.parametrize(
    "files, expected_indexed",
    [
        ({}, []),
        ({"logo.png": b"image", "empty.py": b""}, []),
        ({"blank.py": b" \n\t\n"}, [(Path("blank.py"), "ok")]),
    ],
    ids=["empty-repo", "all-filtered", "whitespace-only"],
)
def test_repo_without_usable_text_produces_no_chunks(tmp_path, files, expected_indexed):
    for name, content in files.items():
        (tmp_path / name).write_bytes(content)

    indexed, _ = walk_repo(tmp_path)
    assert indexed == expected_indexed
    for relative, _ in indexed:
        assert chunk_files(tmp_path / relative, relative) == []


def test_chunk_ranges_restart_for_each_indexed_file(tmp_path):
    nested = Path("src/app.py")
    (tmp_path / nested).parent.mkdir()
    (tmp_path / nested).write_bytes(b"nested\n" * 51)
    (tmp_path / "app.py").write_bytes(b"root")
    (tmp_path / "fake.txt").write_bytes(b"binary\x00")

    indexed, _ = walk_repo(tmp_path)
    chunks = [
        Chunk.model_validate(row)
        for relative, _ in sorted(indexed)
        for row in chunk_files(tmp_path / relative, relative)
    ]

    assert [(c.file_path, c.start_line, c.end_line, c.text) for c in chunks] == [
        ("app.py", 1, 1, "root"),
        (str(nested), 1, 50, "nested\n" * 50),
        (str(nested), 41, 51, "nested\n" * 11),
    ]
