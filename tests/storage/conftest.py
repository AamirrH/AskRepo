import importlib.util
from pathlib import Path
import sys
from types import ModuleType
from unittest.mock import Mock

import pytest


@pytest.fixture
def store(monkeypatch, encoder):
    """Keep the real encoder wrapper but isolate database access by default."""
    path = Path(__file__).resolve().parents[2] / "storage" / "store.py"
    monkeypatch.setenv("DATABASE_URL", "test-only")
    driver = ModuleType("psycopg")
    driver.connect = Mock(side_effect=AssertionError("Unexpected database access"))
    adapter = ModuleType("pgvector.psycopg")
    adapter.register_vector = Mock()

    spec = importlib.util.spec_from_file_location("store_under_test", path)
    module = importlib.util.module_from_spec(spec)
    with monkeypatch.context() as imports:
        imports.setitem(sys.modules, "psycopg", driver)
        imports.setitem(sys.modules, "pgvector.psycopg", adapter)
        spec.loader.exec_module(module)
    return module
