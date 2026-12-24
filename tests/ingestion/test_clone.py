import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from ingestion.ingest import clone_url


URL = "https://github.com/example/sample.git"


def test_clone_uses_shallow_checkout(tmp_path: Path):
    destination = tmp_path / "repo with spaces"
    with patch("ingestion.ingest.run_clone") as run:
        result = clone_url(URL, str(destination))

    assert result == destination
    run.assert_called_once_with(
        ["git", "-c", "core.longpaths=true", "clone", "--depth", "1", URL, str(destination)],
        timeout=120,
    )


def test_existing_checkout_is_reused(tmp_path: Path):
    existing = tmp_path / "local.py"
    existing.write_bytes(b"local edits")
    with patch("ingestion.ingest.run_clone") as run:
        assert clone_url(URL, str(tmp_path)) == tmp_path

    run.assert_not_called()
    assert existing.read_bytes() == b"local edits"


def test_clone_propagates_git_failure(tmp_path: Path):
    error = subprocess.CalledProcessError(128, ["git", "clone"])
    with patch("ingestion.ingest.run_clone", side_effect=error):
        with pytest.raises(subprocess.CalledProcessError) as caught:
            clone_url(URL, str(tmp_path / "missing"))
    assert caught.value is error
