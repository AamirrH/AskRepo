import pytest

from citations import parse_citations, verify_citations
from models import RetrievedChunk


@pytest.mark.parametrize("text", ["", "no references", "a:1-3", "[x:1]", "[x:y:2-3]", "[a:3-]"])
def test_invalid_labels(text):
    assert parse_citations(text) == []


def test_counts_occurrences_in_order():
    source = RetrievedChunk(file_path="src/a.py", start_line=1, end_line=3, text="", distance=0)
    text = "[src/a.py:1-3] [src/a.py:1-3] [a.py:1-3] [src/a.py:2-3] [src/a.py:1-4]"
    assert parse_citations(text)[:2] == [("src/a.py", 1, 3)] * 2
    assert verify_citations(text, [source, source]) == {"verified": 2, "total": 5}
    assert verify_citations(text, []) == {"verified": 0, "total": 5}
    assert verify_citations("", [source]) == {"verified": 0, "total": 0}
