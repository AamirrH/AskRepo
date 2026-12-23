import re
from collections.abc import Iterable

from models import RetrievedChunk


_PATTERN = re.compile(r"\[([^\]:]+):(\d+)-(\d+)\]")


def parse_citations(answer: str) -> list[tuple[str, int, int]]:
    return [(path, int(start), int(end)) for path, start, end in _PATTERN.findall(answer)]


def verify_citations(answer: str, sources: Iterable[RetrievedChunk]) -> dict[str, int]:
    known = {(c.file_path, c.start_line, c.end_line) for c in sources}
    labels = parse_citations(answer)
    return {"verified": sum(label in known for label in labels), "total": len(labels)}
