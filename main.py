"""Run Verbatim from a GitHub URL to ranked excerpts or a cited answer."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from core.config import required_setting
from generation.answer import answer
from generation.response import InvalidAnswerError
from ingestion.ingest import chunk_files, clone_url, walk_repo


ROOT = Path(__file__).resolve().parent


def parse_inputs(argv):
    parser = argparse.ArgumentParser(
        description="Index a public GitHub repository and ask a question.",
        epilog="Answers send excerpts to OpenRouter and may cost credits. "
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


def index_repo(url):
    # clone_url reuses existing directories. Give each run a fresh destination.
    scratch = ROOT / "tmp"
    scratch.mkdir(exist_ok=True)
    print("Cloning repository...", flush=True)
    with TemporaryDirectory(dir=scratch) as work:
        root = clone_url(url, str(Path(work) / "checkout"))
        files, _ = walk_repo(root)
        chunks = []
        for relative, _ in files:
            path = root / relative
            if path.is_symlink() or path.name.startswith(".env"):
                continue
            chunks.extend(chunk_files(path, relative))

    # An empty replacement would erase a previously usable index.
    if not chunks:
        print("No usable chunks found. The index was left unchanged.", file=sys.stderr)
        return False

    print(f"Embedding {len(chunks)} chunks...", flush=True)
    from storage.store import store_chunks

    count = store_chunks(url, chunks)
    print(f"Stored {count} chunks.")
    return True


def main(argv=None):
    try:
        args = parse_inputs(argv)
        try:
            required_setting("DATABASE_URL")
            if not args.search_only:
                required_setting("OPENROUTER_API_KEY")
        except RuntimeError as error:
            print(error, file=sys.stderr)
            return 1
        if not args.search_only:
            print("Answer mode sends excerpts to OpenRouter and may use credits.")

        # Keep model downloads inside the project unless explicitly configured.
        os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))
        if not args.reuse_index and not index_repo(args.url):
            return 1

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
    except subprocess.CalledProcessError:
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
