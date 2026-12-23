"""Run Verbatim from a GitHub URL to ranked excerpts or a cited answer."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from citations import verify_citations
from models.api import AskRequest, AskResponse, IndexRequest, IndexResponse
from core.config import required_setting, setting
from generation.answer import answer
from generation.response import InvalidAnswerError
from ingestion.ingest import IndexLimitError, index_repo


ROOT = Path(__file__).resolve().parent


app = FastAPI(title="Verbatim")
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))


def cors(app):
    # Resolve configuration when the ASGI stack starts, not when importing the CLI.
    origins = setting("CORS_ORIGINS") or "http://localhost:5173"
    allowed = [o.strip().rstrip("/") for o in origins.split(",") if o.strip() and "*" not in o]
    return CORSMiddleware(app, allow_origins=allowed, allow_methods=["GET", "POST"],
                          allow_headers=["Content-Type"])


app.add_middleware(cors)


@app.get("/health")
def health():
    return {"status": "ok"}


def indexed_count(url: str) -> int:
    import psycopg

    with psycopg.connect(required_setting("DATABASE_URL")) as conn:
        row = conn.execute(
            "SELECT count(*) FROM chunks c JOIN repos r ON r.id = c.repo_id WHERE r.url = %s",
            (url,),
        ).fetchone()
        return row[0]


@app.post("/repos", response_model=IndexResponse, status_code=201,
          responses={200: {"model": IndexResponse}})
def create_repo(body: IndexRequest, response: Response):
    url = body.repo_url
    count = 0 if body.reindex else indexed_count(url)
    if count:
        response.status_code = 200
        return IndexResponse(repo_url=url, chunks_indexed=count, already_indexed=True)
    try:
        count = index_repo(url)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise HTTPException(400, "Could not clone this public repository within 120 seconds.") from None
    except IndexLimitError as error:
        raise HTTPException(400, str(error)) from None
    if not count:
        raise HTTPException(400, "No indexable content found.")
    return IndexResponse(repo_url=url, chunks_indexed=count, already_indexed=False)


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest):
    try:
        result = answer(body.repo_url, body.question, body.k)
    except InvalidAnswerError:
        raise HTTPException(502, "The provider returned an invalid answer.") from None
    if not result["sources"]:
        raise HTTPException(404, "repo not indexed yet")
    text = result["answer"]
    return AskResponse(
        **result,
        citations=verify_citations(text, result["sources"]),
        not_found=text.strip().startswith("I couldn't find this in the repository"),
    )


def parse_inputs(argv):
    parser = argparse.ArgumentParser(
        description="Index a public GitHub repository and ask a question.",
        epilog="Answers send excerpts to the configured provider and may cost credits. "
               "Use --search-only for local retrieval.",
    )
    parser.add_argument("url", nargs="?", help="https://github.com/owner/repo")
    parser.add_argument("question", nargs="?", help="question in quotes")
    parser.add_argument("-k", "--top-k", type=int, default=5, help="number of sources (default 5)")
    parser.add_argument("--reuse-index", action="store_true", help="skip cloning and indexing")
    parser.add_argument("--search-only", action="store_true", help="print local matches without an LLM")
    args = parser.parse_args(argv)
    if args.top_k < 1:
        parser.error("top-k must be positive")

    url = args.url if args.url is not None else input("GitHub repository URL: ")
    args.url = url.strip().rstrip("/").removesuffix(".git")
    if not re.fullmatch(r"https://github\.com/[\w-]+/[\w.-]+", args.url, re.ASCII):
        parser.error("expected https://github.com/owner/repo")
    if args.url.split("/")[-1] in {".", ".."}:
        parser.error("invalid repository name")

    if args.question is None:
        args.question = input("Question: ")
    args.question = args.question.strip()
    if not args.question:
        parser.error("enter a nonempty question")
    return args


def main(argv=None):
    try:
        args = parse_inputs(argv)
        try:
            required_setting("DATABASE_URL")
            if not args.search_only:
                required_setting("OPENAI_API_KEY" if setting("LLM_PROVIDER") == "openai" else "OPENROUTER_API_KEY")
        except RuntimeError as error:
            print(error, file=sys.stderr)
            return 1
        if not args.search_only:
            print("Answer mode sends excerpts to the configured provider and may use credits.")

        # Keep model downloads inside the project unless explicitly configured.
        os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))
        if not args.reuse_index:
            print("Indexing repository...", flush=True)
            count = index_repo(args.url)
            if not count:
                print("No usable chunks found. The index was left unchanged.", file=sys.stderr)
                return 1
            print(f"Stored {count} chunks.")

        if args.search_only:
            from retrieval.vector_search import retrieve

            sources = retrieve(args.url, args.question, args.top_k)
        else:
            result = answer(args.url, args.question, args.top_k)
            sources = result["sources"]
            print(result["answer"])

        if not sources:
            print("No matches. Check the URL or run without --reuse-index.", file=sys.stderr)
            return 1

        print("\nRetrieved sources:")
        for rank, source in enumerate(sources, 1):
            label = f"{source.file_path}:{source.start_line}-{source.end_line}"
            print(f"{rank}. {label}  distance={source.distance:.3f}")
            if args.search_only:
                print(source.text)
        return 0

    except (KeyboardInterrupt, EOFError):
        print("Cancelled.", file=sys.stderr)
        return 130
    except IndexLimitError as error:
        print(error, file=sys.stderr)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        print("Clone failed. Check the URL and repository access.", file=sys.stderr)
    except ModuleNotFoundError as error:
        print(f"Missing module {error.name}. See README.md for installation.", file=sys.stderr)
    except InvalidAnswerError as error:
        print(f"Invalid answer: {error}", file=sys.stderr)
    except Exception as error:
        # Provider and database exceptions can include credentials or source text.
        print(f"Request failed ({type(error).__name__}). Check the database, model and provider settings.",
              file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
