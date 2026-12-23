# answer.py
# JOB OF THIS FILE: take a question, fetch the best chunks from the DB,
# hand them to an LLM, and get back an answer that cites its sources.

from functools import cache

from core.config import required_setting, setting
from generation.prompt import SYSTEM, format_context
from generation.response import checked_answer


DEFAULT_MODEL = "openai/gpt-4.1-nano"


@cache
def get_client():
    # Wait for a nonempty search result before requiring an API key.
    if setting("LLM_PROVIDER") == "openai":
        from openai import OpenAI
        return OpenAI(api_key=required_setting("OPENAI_API_KEY"),
                      base_url="https://api.openai.com/v1")

    key = required_setting("OPENROUTER_API_KEY")

    from openai import OpenAI          # the official OpenAI library speaks OpenRouter's API

    # Create one reusable connection object. Pass the OpenRouter key explicitly
    # so the SDK never falls back to an unrelated OpenAI account.
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key)


def answer(repo_url: str, question: str, k: int = 5) -> dict:
    # Main function. Returns a dict with the answer text AND the chunks used,
    # so the caller (later: your API) can show sources next to the answer.

    from retrieval.vector_search import retrieve  # question in, top-k chunks out

    chunks = retrieve(repo_url, question, k)
    # Step 1: your retrieval code. Embeds the question, searches pgvector,
    # returns the k closest chunks (best match first).

    if not chunks:
        # No chunks means the repo URL was never indexed, or the index is empty.
        # We stop here instead of calling the LLM with no context, which would
        # waste money and tempt the model to make something up.
        return {"answer": "No indexed content found for this repo.", "sources": []}

    resp = get_client().chat.completions.create(
        # Step 2: send the request to the LLM and wait for its reply.
        # OpenRouter identifies the model by provider and name.
        model=("gpt-4.1-nano" if setting("LLM_PROVIDER") == "openai"
               else setting("OPENROUTER_MODEL") or DEFAULT_MODEL),
        temperature=0,
        # Temperature = randomness. 0 means "always pick the most likely words",
        # so the same question gives (almost) the same answer each time.
        # That matters for evals: you want changes in results to come from YOUR changes,
        # not from random noise.
        messages=[
            # The conversation we send: a list of messages, each with a role.
            {"role": "system", "content": SYSTEM},
            # role "system" = the rules from above.
            {"role": "user", "content": f"<context>\n{format_context(chunks)}\n</context>\n\nQuestion: {question}"},
            # role "user" = the actual request: the retrieved chunks first, then the question.
            # This is the "augmented" part of RAG: the question plus the evidence.
        ],
    )

    # resp.choices is a list of possible replies; we asked for one, so [0].
    # .message.content is the reply text.
    # "sources" returns the chunk objects so we can check citations against them.
    return {"answer": checked_answer(resp, chunks), "sources": chunks}


if __name__ == "__main__":
    # This block runs only when you do `python -m generation.answer ...`,
    # not when another file imports answer().
    import sys

    out = answer(sys.argv[1], sys.argv[2])
    # sys.argv[0] is the script name, [1] is the first thing you typed after it (repo URL),
    # [2] is the second (the question, in quotes so it counts as one argument).

    print(out["answer"])                  # the LLM's answer, with [path:start-end] citations
    print("\nRETRIEVED:")                 # debug view: what retrieval actually gave the LLM
    for c in out["sources"]:
        print(f"  {c.file_path}:{c.start_line}-{c.end_line}  distance={c.distance:.3f}")
        # Print each chunk's location and distance (3 decimals).
        # Compare this list with the citations in the answer. If the answer cites a
        # chunk that isn't in this list, the model invented a citation.
