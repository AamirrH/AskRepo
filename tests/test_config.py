import os

import pytest

from core import config


@pytest.fixture
def local_config(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setattr(config, "ENV_FILE", path)
    for key in ("DATABASE_URL", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(key, raising=False)
    return path


def test_local_settings_do_not_depend_on_working_directory(local_config, monkeypatch):
    local_config.write_text(
        'DATABASE_URL="test-db" # comment\n'
        'GEMINI_API_KEY="offline#example"\n'
        'TEST_PREFIX=gemini\n'
        'GEMINI_MODEL=${TEST_PREFIX}-test\n',
        encoding="utf-8-sig",
    )
    subdir = local_config.parent / "nested"
    subdir.mkdir()
    monkeypatch.chdir(subdir)
    assert config.required_setting("DATABASE_URL") == "test-db"
    assert config.required_setting("GEMINI_API_KEY") == "offline#example"
    assert config.setting("GEMINI_MODEL") == "gemini-test"
    assert "GEMINI_API_KEY" not in os.environ


def test_explicit_environment_wins(local_config, monkeypatch):
    local_config.write_text("DATABASE_URL=local", encoding="utf-8")
    monkeypatch.setenv("DATABASE_URL", "isolated-test-db")
    assert config.required_setting("DATABASE_URL") == "isolated-test-db"


def test_example_is_never_a_fallback(local_config):
    local_config.with_name(".env.example").write_text(
        "DATABASE_URL=placeholder", encoding="utf-8"
    )
    assert config.setting("GEMINI_MODEL") == ""
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        config.required_setting("DATABASE_URL")


@pytest.mark.parametrize("line", ["GEMINI_API_KEY", "GEMINI_API_KEY=", 'GEMINI_API_KEY="  "'])
def test_blank_required_value_is_rejected(local_config, line):
    local_config.write_text(line, encoding="utf-8")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        config.required_setting("GEMINI_API_KEY")
