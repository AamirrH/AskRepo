from pathlib import Path

from ingest import chunk_files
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
