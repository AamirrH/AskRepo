from importlib import import_module
import sys
from types import ModuleType
from unittest.mock import Mock

import pytest

pytest_plugins = ["tests.postgres"]


@pytest.fixture
def encoder(monkeypatch):
    """Import the encoder with an offline model for each test."""
    import embeddings

    transformers = ModuleType("sentence_transformers")
    transformers.SentenceTransformer = Mock()
    monkeypatch.setitem(sys.modules, "sentence_transformers", transformers)
    monkeypatch.delitem(sys.modules, "embeddings.encoder", raising=False)
    monkeypatch.delattr(embeddings, "encoder", raising=False)
    try:
        yield import_module("embeddings.encoder")
    finally:
        sys.modules.pop("embeddings.encoder", None)
        del embeddings.encoder
