from pathlib import Path

import pytest

from ingestion import ingest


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
