from types import SimpleNamespace

import pytest

from generation.prompt import NOT_FOUND
from generation.response import InvalidAnswerError, checked_answer
from models import RetrievedChunk


@pytest.fixture
def chunks():
    return [
        RetrievedChunk(file_path=path, start_line=1, end_line=3, text="abc", distance=0.0)
        for path in ("a.py", "pages/[id]/世界 file.ts")
    ]


def response(content, reason="stop"):
    choice = SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=reason)
    return SimpleNamespace(choices=[choice])


@pytest.mark.parametrize("text", [
    "A [a.py:1-3].",
    "A [a.py:1-3] and B [pages/[id]/世界 file.ts:1-3].",
    "Two references [a.py:1-3][a.py:1-3]",
    "[Example](https://example.org) [a.py:1-3]",
    NOT_FOUND,
])
def test_accepts_exact_citations_or_abstention(chunks, text):
    assert checked_answer(response(f"  {text}\n"), chunks) == text


@pytest.mark.parametrize("text", [
    "No supporting reference.",
    "See a.py:1-3.",
    "See [a.py:1].",
    "Wrong file [b.py:1-3]",
    "Wrong start [a.py:0-3]",
    "Wrong end [a.py:1-4]",
    "Partial match [a.py:1-3] [b.py:1-3]",
    "Wrong case [A.py:1-3]",
    "Reversed [a.py:3-1]",
    NOT_FOUND + " But I think it is in main.",
])
def test_rejects_missing_or_unretrieved_citations(chunks, text):
    with pytest.raises(InvalidAnswerError):
        checked_answer(response(text), chunks)


@pytest.mark.parametrize("content", [None, "", " \n\t", []])
def test_no_answer_text(chunks, content):
    with pytest.raises(InvalidAnswerError, match="no answer text"):
        checked_answer(response(content), chunks)


@pytest.mark.parametrize("reason", ["content_filter", "length", "error"])
def test_incomplete_answers_are_rejected_even_with_valid_citations(chunks, reason):
    with pytest.raises(InvalidAnswerError, match="did not complete"):
        checked_answer(response("Correct [a.py:1-3]", reason), chunks)


def test_empty_choices_have_clear_error(chunks):
    with pytest.raises(InvalidAnswerError, match="no choices"):
        checked_answer(SimpleNamespace(choices=[]), chunks)
