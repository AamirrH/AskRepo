from collections.abc import Iterable

from models import RetrievedChunk


SYSTEM = """You answer questions about a code repository using ONLY the context chunks provided.
Rules:
- Cite every claim as [path:start-end], copying the label from the chunk header exactly.
- If the context does not contain the answer, reply exactly: I couldn't find this in the repository.
- Do not use outside knowledge about the repo. Never invent files or line numbers."""
# The "system prompt" = standing instructions the model follows for the whole conversation.
# Line by line:
#  - "ONLY the context chunks"   -> stops the model from answering out of its own memory
#  - "Cite every claim as ..."   -> forces citations in a format we can check with a regex later
#  - "reply exactly: ..."        -> gives a fixed "I don't know" sentence, so your code/evals can detect it
#  - "Never invent files..."     -> reduces fake citations (it still can happen, so compare with the returned sources)


def format_context(chunks: Iterable[RetrievedChunk]) -> str:
    # Turns the list of chunk objects into ONE big text block to paste into the prompt.
    return "\n\n---\n\n".join(
        # "\n\n---\n\n".join(...) glues the pieces together with a visible separator line
        # between chunks, so the model can tell where one chunk ends and the next begins.
        f"[{c.file_path}:{c.start_line}-{c.end_line}]\n{c.text}" for c in chunks
        # For each chunk, build:   [src/app.py:41-90]
        #                          ...the actual code text...
        # The bracketed header is the "label". The model is told to copy it into its
        # citations, so citations come out in the exact format we expect.
    )
