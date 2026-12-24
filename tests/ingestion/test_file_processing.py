from pathlib import Path

import pytest

from ingestion.ingest import MAX_BYTES, should_index, walk_repo


def test_lockfiles_are_rejected_before_content_checks(tmp_path: Path):
    names = [
        "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
        "poetry.lock", "uv.lock", "Cargo.lock",
    ]
    for name in names:
        path = tmp_path / name
        path.touch()
        assert should_index(path) == (False, "lockfile"), name


def test_binary_extensions_ignore_case(tmp_path: Path):
    extensions = [
        "png", "jpg", "jpeg", "gif", "svg", "ico", "pdf", "zip", "mp4",
        "woff", "woff2", "ttf", "exe", "so", "jar", "class", "pyc", "PnG",
    ]
    for extension in extensions:
        path = tmp_path / f"sample.min.{extension}"
        path.write_bytes(b"plain text")
        assert should_index(path) == (False, "extension-file"), extension


def test_regular_text_and_near_matches_are_indexed(tmp_path: Path):
    for name in ["LICENSE", ".gitignore", "notes.png.md", "yarn.lock.bak", "app.py"]:
        path = tmp_path / name
        path.write_text("café\n", encoding="utf-8")
        assert should_index(path) == (True, "ok"), name


def test_empty_file_is_skipped(tmp_path: Path):
    path = tmp_path / "empty.py"
    path.touch()
    assert should_index(path) == (False, "empty")


def test_size_limit_is_inclusive_and_measured_in_bytes(tmp_path: Path):
    path = tmp_path / "notes.txt"
    content = "é".encode("utf-8") * 100_000
    path.write_bytes(content)
    assert should_index(path) == (True, "ok")

    path.write_bytes(content + b"x")
    assert should_index(path) == (False, "too large (200001 bytes)")


def test_png_disguised_as_text_is_skipped(tmp_path: Path):
    path = tmp_path / "image.txt"
    path.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    assert should_index(path) == (False, "binary content")


def test_null_at_end_of_first_kilobyte_is_detected(tmp_path: Path):
    path = tmp_path / "data"
    path.write_bytes(b"x" * 1023 + b"\x00more")
    assert should_index(path) == (False, "binary content")


@pytest.mark.parametrize("offset", [1024, MAX_BYTES - 1])
def test_late_nul_is_rejected_before_chunking(tmp_path: Path, offset):
    path = tmp_path / "data.txt"
    path.write_bytes(b"x" * offset + b"\x00")
    assert should_index(path) == (False, "binary content")


def test_empty_repository(tmp_path: Path):
    assert walk_repo(tmp_path) == ([], [])


def test_walk_prunes_ignored_directories_at_any_depth(tmp_path: Path):
    for name in [
        ".git", "node_modules", "venv", ".venv", "__pycache__",
        "dist", "build", ".next", "target",
    ]:
        for parent in [tmp_path, tmp_path / "src"]:
            nested = parent / name / "nested"
            nested.mkdir(parents=True)
            (nested / "hidden.py").write_bytes(b"ignored")

    visible = Path("src/build_tools/tool.py")
    (tmp_path / visible).parent.mkdir()
    (tmp_path / visible).write_bytes(b"visible")
    assert walk_repo(tmp_path) == ([(visible, "ok")], [])


def test_walk_preserves_relative_paths_and_skip_reasons(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "app.py").write_bytes(b"root")
    (tmp_path / "src/app.py").write_bytes(b"nested")
    (tmp_path / "src/empty.py").touch()
    (tmp_path / "src/data.txt").write_bytes(b"\0")
    (tmp_path / "uv.lock").write_bytes(b"lock")
    (tmp_path / "logo.PNG").write_bytes(b"png")

    indexed, skipped = walk_repo(tmp_path)

    # Filesystem iteration order varies across platforms.
    assert sorted(indexed) == [(Path("app.py"), "ok"), (Path("src/app.py"), "ok")]
    assert sorted(skipped) == sorted([
        (Path("src/empty.py"), "empty"),
        (Path("src/data.txt"), "binary content"),
        (Path("uv.lock"), "lockfile"),
        (Path("logo.PNG"), "extension-file"),
    ])
