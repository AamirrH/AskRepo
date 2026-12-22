import os
from functools import cache
from pathlib import Path

from dotenv import dotenv_values


ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


@cache
def _file_settings():
    # Read only the project file. Keep secrets out of child process environments.
    return dotenv_values(ENV_FILE, encoding="utf-8-sig")


def setting(name: str) -> str:
    if name in os.environ:
        return os.environ[name].strip()
    return (_file_settings().get(name) or "").strip()


def required_setting(name: str) -> str:
    value = setting(name)
    if not value:
        raise RuntimeError(f"Set {name} in the project .env or process environment.")
    return value
