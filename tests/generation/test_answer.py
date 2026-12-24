import runpy
import sys
from types import ModuleType
from unittest.mock import Mock

import pytest

from generation.answer import answer
from generation.prompt import SYSTEM
from generation.response import InvalidAnswerError
from models import RetrievedChunk


URL = "https://example.org/owner/project"
QUESTION = "Where is café defined?\nKeep it short."
REPLY = "In the entry point [src/app.py:41-42]."


@pytest.fixture
def retrieve(monkeypatch, sdk):
    module = ModuleType("retrieval.vector_search")
    module.retrieve = Mock(return_value=[
        RetrievedChunk(file_path="src/app.py", start_line=41, end_line=42,
                       text="def café():\n    pass", distance=0.12345),
        RetrievedChunk(file_path="lib.py", start_line=1, end_line=1,
                       text="import os", distance=0.7),
    ])
    monkeypatch.setitem(sys.modules, module.__name__, module)
    sdk.reply(REPLY)
    return module.retrieve


def test_chat_request_contract_and_returned_sources(retrieve, sdk):
    result = answer(URL, QUESTION)
    retrieve.assert_called_once_with(URL, QUESTION, 5)
    sdk.client.assert_called_once_with(
        api_key="offline-test", base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
    )
    sdk.create.assert_called_once_with(
        model="gemini-3.1-flash-lite",
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": (
                "<context>\n[src/app.py:41-42]\ndef café():\n    pass"
                "\n\n---\n\n[lib.py:1-1]\nimport os\n</context>\n\nQuestion: " + QUESTION
            )},
        ],
    )
    assert result == {"answer": REPLY, "sources": retrieve.return_value}


@pytest.mark.parametrize("k", [0, 1, 10])
def test_empty_search_needs_no_credentials(retrieve, sdk, monkeypatch, k):
    monkeypatch.delenv("GEMINI_API_KEY")
    retrieve.return_value = []
    assert answer(URL, QUESTION, k=k) == {
        "answer": "No indexed content found for this repo.", "sources": []
    }
    retrieve.assert_called_once_with(URL, QUESTION, k)
    sdk.client.assert_not_called()


@pytest.mark.parametrize("key", [None, "", "   "])
def test_missing_gemini_key_never_uses_legacy_credentials(retrieve, sdk, monkeypatch, key):
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-test-account")
    monkeypatch.setenv("OPENROUTER_API_KEY", "unused-router-key")
    if key is None:
        monkeypatch.delenv("GEMINI_API_KEY")
    else:
        monkeypatch.setenv("GEMINI_API_KEY", key)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        answer(URL, QUESTION)
    sdk.client.assert_not_called()


@pytest.mark.parametrize("model", [" gemini-3.5-flash ", "  ", ""])
def test_model_selection(retrieve, sdk, monkeypatch, model):
    monkeypatch.setenv("GEMINI_MODEL", model)
    answer(URL, QUESTION)
    assert sdk.create.call_args.kwargs["model"] == (model.strip() or "gemini-3.1-flash-lite")


def test_client_reuse_does_not_share_conversation_state(retrieve, sdk):
    answer(URL, "first question")
    retrieve.return_value = retrieve.return_value[1:]
    sdk.reply("It imports os [lib.py:1-1].")
    answer(URL + "-fork", "second question", k=1)
    sdk.client.assert_called_once()
    assert sdk.create.call_count == 2
    messages = sdk.create.call_args.kwargs["messages"]
    assert len(messages) == 2
    assert messages[1]["content"] == "<context>\n[lib.py:1-1]\nimport os\n</context>\n\nQuestion: second question"


def test_previous_repository_citation_cannot_be_reused(retrieve, sdk):
    answer(URL, "first question")
    retrieve.return_value = retrieve.return_value[1:]
    with pytest.raises(InvalidAnswerError, match="unknown source"):
        answer(URL + "-fork", "second question", k=1)


def test_abstention_keeps_retrieved_evidence(retrieve, sdk):
    refusal = "I couldn't find this in the repository."
    sdk.reply(refusal)
    assert answer(URL, QUESTION) == {"answer": refusal, "sources": retrieve.return_value}


def test_retrieval_error_does_not_call_provider(retrieve, sdk):
    retrieve.side_effect = ConnectionError("database unavailable")
    with pytest.raises(ConnectionError, match="database unavailable"):
        answer(URL, QUESTION)
    sdk.client.assert_not_called()


def test_provider_timeout_is_not_an_abstention(retrieve, sdk):
    sdk.create.side_effect = TimeoutError("provider timeout")
    with pytest.raises(TimeoutError, match="provider timeout"):
        answer(URL, QUESTION)
    sdk.create.assert_called_once()


def test_cli_displays_answer_and_ranked_sources(retrieve, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["answer", URL, QUESTION])
    runpy.run_path("generation/answer.py", run_name="__main__")
    assert capsys.readouterr().out.splitlines() == [
        REPLY, "", "RETRIEVED:",
        "  src/app.py:41-42  distance=0.123",
        "  lib.py:1-1  distance=0.700",
    ]


@pytest.mark.parametrize("legacy", ["openai", "openrouter"])
def test_legacy_settings_cannot_redirect_gemini_requests(retrieve, sdk, monkeypatch, legacy):
    monkeypatch.setenv("LLM_PROVIDER", legacy)
    monkeypatch.setenv("OPENROUTER_MODEL", "obsolete")
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    answer(URL, QUESTION)
    sdk.client.assert_called_once_with(
        api_key="offline-test", base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
    )
    assert sdk.create.call_args.kwargs["model"] == "gemini-3.1-flash-lite"
