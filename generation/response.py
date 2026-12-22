import re

from generation.prompt import NOT_FOUND, citation
from models import RetrievedChunk


class InvalidAnswerError(ValueError):
    """The provider returned an unusable answer, distinct from missing evidence."""


def checked_answer(response, chunks: list[RetrievedChunk]) -> str:
    if not response.choices:
        raise InvalidAnswerError("The provider returned no choices.")
    choice = response.choices[0]
    if getattr(choice, "finish_reason", None) in {"length", "content_filter", "error"}:
        raise InvalidAnswerError("The provider did not complete the answer.")

    text = choice.message.content
    if not isinstance(text, str) or not text.strip():
        raise InvalidAnswerError("The provider returned no answer text.")
    text = text.strip()
    if text == NOT_FOUND:
        return text

    # Compare exact labels, including both endpoints. This verifies provenance
    # of the citation, not whether the cited code supports the model's claim.
    allowed = {citation(chunk) for chunk in chunks}
    # A path may itself include a bracketed directory, e.g. pages/[id]/app.py.
    labels = re.findall(r"\[(?:[^\[\]\n]|\[[^\[\]\n]*\])+:\d+-\d+\]", text)
    if not labels:
        raise InvalidAnswerError("The answer has no source citation.")
    if any(label not in allowed for label in labels):
        raise InvalidAnswerError("The answer cites an unknown source.")
    return text
