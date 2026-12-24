from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock

import pytest

from ingestion import checkout, ingest


@pytest.mark.parametrize("fail", [False, True])
def test_checkout_outside_reload_tree_is_cleaned_up(monkeypatch, fail):
    project = Path(ingest.__file__).resolve().parents[1]
    checkouts = []

    def clone(url, dest):
        root = Path(dest).resolve()
        checkouts.append(root)
        root.mkdir()
        (root / "module.py").write_bytes(b"")
        if fail:
            raise TimeoutError("clone interrupted")
        return root

    monkeypatch.setattr(ingest, "clone_url", clone)
    url = "https://github.com/example/repo"
    if fail:
        with pytest.raises(TimeoutError, match="clone interrupted"):
            ingest.index_repo(url)
    else:
        assert ingest.index_repo(url) == 0

    root, = checkouts
    assert not root.is_relative_to(project)
    assert not root.parent.exists()


def test_cleanup_retries_a_transient_lock(monkeypatch):
    directory = Mock()
    directory.cleanup.side_effect = [PermissionError(), None]
    monkeypatch.setattr(checkout.tempfile, "TemporaryDirectory", lambda **kw: directory)
    with checkout.checkout_directory():
        pass
    assert directory.cleanup.call_count == 2


def test_permanent_lock_preserves_timeout(monkeypatch, caplog):
    directory = Mock()
    directory.cleanup.side_effect = PermissionError("index.lock")
    monkeypatch.setattr(checkout.tempfile, "TemporaryDirectory", lambda **kw: directory)
    monkeypatch.setattr(checkout.time, "sleep", lambda seconds: None)
    error = subprocess.TimeoutExpired("git", 120)
    with pytest.raises(subprocess.TimeoutExpired) as caught:
        with checkout.checkout_directory():
            raise error
    assert caught.value is error
    assert "Could not remove" in caplog.text


def test_nonzero_clone_exit_is_reported():
    with pytest.raises(subprocess.CalledProcessError) as caught:
        checkout.run_clone([sys.executable, "-c", "raise SystemExit(128)"], timeout=5)
    assert caught.value.returncode == 128


@pytest.mark.skipif(sys.platform != "win32", reason="Windows file sharing semantics")
def test_timeout_releases_child_process_lock(tmp_path):
    lock = tmp_path / "index.lock"
    child = "import sys,time; f=open(sys.argv[1], 'w'); time.sleep(15)"
    parent = "import sys,subprocess; subprocess.run([sys.executable,'-c',*sys.argv[1:]])"
    with pytest.raises(subprocess.TimeoutExpired):
        checkout.run_clone([sys.executable, "-c", parent, child, str(lock)], timeout=2)
    # Unlink fails on Windows if the child still owns the open file.
    lock.unlink()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows extended paths")
def test_deep_checkout_is_indexable_and_removed():
    with checkout.checkout_directory() as work:
        root = Path(work)
        source = root / ("a" * 120) / ("b" * 120) / "example.py"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"pass")
        indexed, _ = ingest.walk_repo(root)
        assert len(indexed) == 1
        assert root / indexed[0][0] == source
    assert not root.exists()
