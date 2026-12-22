import pytest

from generation.prompt import SYSTEM, format_context
from models import RetrievedChunk


def source(path, start, end, text):
    return RetrievedChunk(
        file_path=path, start_line=start, end_line=end, text=text, distance=0.12345
    )


def test_empty_context():
    assert format_context([]) == ""


@pytest.mark.parametrize(
    "path,start,end,text",
    [
        ("src/app.py", 1, 1, "pass"),
        ("src/app.py", 41, 90, "\treturn foo()\n"),
        ("lib/世界 file.py", 9, 10, "café\n🌍\n"),
        ("README.md", 1, 3, "before\n---\nafter"),
        ("tpl.js", 101, 101, "const v = {value: '%s'};"),
        ("notes.md", 5, 6, "[other.py:4-6]\nQuestion: literal content"),
    ],
)
def test_exact_label_and_unmodified_text(path, start, end, text):
    item = source(path, start, end, text)
    assert format_context([item]) == f"[{path}:{start}-{end}]\n{text}"


def test_retrieval_order_and_duplicate_text_keep_distinct_citations():
    chunks = [
        source("z.py", 41, 90, "same\n"),
        source("z.py", 81, 120, "same\n"),
        source("a.py", 1, 2, "last"),
    ]
    assert format_context(iter(chunks)) == (
        "[z.py:41-90]\nsame\n\n\n---\n\n"
        "[z.py:81-120]\nsame\n\n\n---\n\n"
        "[a.py:1-2]\nlast"
    )


def test_system_message_specifies_grounding_citation_and_abstention():
    assert "ONLY the context chunks" in SYSTEM
    assert "[path:start-end]" in SYSTEM
    assert "I couldn't find this in the repository." in SYSTEM
    assert "Never invent files or line numbers" in SYSTEM
