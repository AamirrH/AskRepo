import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from generation.answer import get_client


@pytest.fixture
def sdk(monkeypatch):
    """Stand in for the SDK, including the nested Chat Completions response."""
    module = ModuleType("openai")
    module.OpenAI = Mock()
    monkeypatch.setitem(sys.modules, "openai", module)
    monkeypatch.setenv("OPENROUTER_API_KEY", "offline-test")
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
    create = module.OpenAI.return_value.chat.completions.create

    def reply(text):
        message = SimpleNamespace(content=text)
        create.return_value = SimpleNamespace(choices=[SimpleNamespace(message=message)])

    get_client.cache_clear()
    try:
        yield SimpleNamespace(client=module.OpenAI, create=create, reply=reply)
    finally:
        get_client.cache_clear()
