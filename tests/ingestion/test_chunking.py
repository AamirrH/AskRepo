from pathlib import Path

import pytest

from ingestion.ingest import chunk_files
from models import Chunk


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "src" / "sample.py"
    path.parent.mkdir()
    return path


def numbered_lines(count: int) -> list[str]:
    return [f"line {number}\n" for number in range(1, count + 1)]


@pytest.mark.parametrize(
    ("count", "ranges"),
    [
        (0, []),
        (1, [(1, 1)]),
        (3, [(1, 3)]),
        (49, [(1, 49)]),
        (50, [(1, 50)]),
        (51, [(1, 50), (41, 51)]),
        (89, [(1, 50), (41, 89)]),
        (90, [(1, 50), (41, 90)]),
        (91, [(1, 50), (41, 90), (81, 91)]),
        (130, [(1, 50), (41, 90), (81, 130)]),
    ],
)
def test_default_window_boundaries(source, count, ranges):
    source.write_text("".join(numbered_lines(count)), encoding="utf-8")
    rows = chunk_files(source, Path(source.name))
    assert [(row["start_line"], row["end_line"]) for row in rows] == ranges


@pytest.mark.parametrize(
    ("size", "overlap"),
    [(1, 0), (5, 0), (5, 1), (5, 4), (17, 6), (50, 10), (512, 30)],
)
def test_windows_cover_source_with_exact_overlap(source, size, overlap):
    lines = numbered_lines(213)
    source.write_text("".join(lines), encoding="utf-8")
    relative = Path("src/sample.py")

    rows = chunk_files(source, relative, size=size, overlap=overlap)
    chunks = [Chunk.model_validate(row) for row in rows]

    assert chunks[0].start_line == 1
    assert chunks[-1].end_line == len(lines)
    for chunk in chunks:
        assert chunk.file_path == str(relative)
        assert chunk.end_line - chunk.start_line + 1 <= size
        assert chunk.text == "".join(lines[chunk.start_line - 1 : chunk.end_line])

    for left, right in zip(chunks, chunks[1:]):
        assert left.end_line - left.start_line + 1 == size
        assert left.end_line - right.start_line + 1 == overlap
        assert right.end_line > left.end_line


@pytest.mark.parametrize("content", [" ", "\t\n\n", " \n" * 120])
def test_whitespace_only_files_produce_no_chunks(source, content):
    source.write_text(content, encoding="utf-8")
    assert chunk_files(source, Path(source.name)) == []


def test_skipped_windows_do_not_renumber_lines(source):
    source.write_bytes(b"  \n\nfirst\n \n\t\nlast\n \n\n\n")
    rows = chunk_files(source, Path(source.name), size=2, overlap=1)
    assert [(row["start_line"], row["end_line"], row["text"]) for row in rows] == [
        (2, 3, "\nfirst\n"),
        (3, 4, "first\n \n"),
        (5, 6, "\t\nlast\n"),
        (6, 7, "last\n \n"),
    ]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b"first\r\nsecond\r\n", "first\nsecond\n"),
        (b"first\nsecond", "first\nsecond"),
        (b"\tfirst  \n  second  ", "\tfirst  \n  second  "),
        (b"first\nbad\xffbyte", "first\nbad\ufffdbyte"),
        ("café\n世界".encode("utf-8"), "café\n世界"),
        (b"x" * 10_000 + b"\nend", "x" * 10_000 + "\nend"),
    ],
    ids=["crlf", "no-final-newline", "indentation", "invalid-utf8", "unicode", "long-line"],
)
def test_decoded_text_preserves_line_content(source, raw, expected):
    source.write_bytes(raw)
    assert chunk_files(source, Path(source.name)) == [
        {"file_path": source.name, "start_line": 1, "end_line": 2, "text": expected}
    ]


@pytest.mark.parametrize("size, overlap", [(0, 0), (-1, 0), (5, -1), (5, 5), (5, 6)])
def test_invalid_windows_are_rejected(source, size, overlap):
    # An empty file also keeps this test finite if the guard is removed.
    source.touch()
    with pytest.raises(AssertionError):
        chunk_files(source, Path(source.name), size=size, overlap=overlap)
