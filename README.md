# Verbatim

**Ask questions about a GitHub repository and check the answer against the source.** Verbatim retrieves relevant code, sends the excerpts to a language model through OpenRouter, and checks the citation labels in the reply.

> **Question**  Where does Verbatim detect binary files disguised as text?
>
> **Example answer**  The file filter checks the first 1,024 bytes for a null byte. If it finds one, it skips the file as binary content. [`[ingestion/ingest.py:41-90]`](ingestion/ingest.py#L41-L90)

The citation covers the retrieved chunk. The [specific check](ingestion/ingest.py#L55-L57) is on lines 55 through 57. Line numbers are 1-based and inclusive.

## What works today

Run [main.py](main.py) to clone, index and query a repository in one command. The individual modules are also available for inspecting each stage. The ingestion CLI alone previews files and chunks.

```mermaid
flowchart TD
    URL["GitHub repository"] --> Ingest["Clone, filter and chunk"]
    Ingest --> Preview["CLI preview"]
    Ingest --> Store["store_chunks"]
    Store --> Embed["MiniLM chunk embeddings"]
    Embed --> DB[("PostgreSQL 17 + pgvector")]
    Q["Question"] --> Encode["MiniLM query embedding"]
    Encode --> Search["Cosine search scoped to repository URL"]
    DB --> Search
    Search --> Hits{"Any matches?"}
    Hits -->|No| Empty["Return empty sources without an LLM call"]
    Hits -->|Yes| Results["Ranked chunks with line ranges"]
    Results --> Local["Local search results"]
    Results --> Prompt["Question and labeled excerpts"]
    Prompt --> Router["OpenRouter"]
    Router --> Check["Check reply and citation labels"]
    Check --> Answer["Cited answer, abstention or validation error"]
```

[Quick start](#quick-start) | [Build an index](#build-an-index) | [Search](#search-an-indexed-repository) | [Ask a question](#answer-a-question-with-openrouter) | [Tests](#running-focused-tests) | [Roadmap](#roadmap)

## Quick start

You need **Python 3.11+** and **Git** on your PATH. The ingestion CLI uses the Python standard library. The tests also use Pydantic v2 and pytest. The default offline tests and ingestion CLI need no database, model download, or API key.

```sh
git clone https://github.com/AamirrH/Verbatim.git
cd Verbatim
python -m venv .venv
```

Activate the environment in your shell.

| Shell | Command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Command Prompt | `.venv\Scripts\activate.bat` |
| macOS or Linux | `source .venv/bin/activate` |

```sh
python -m pip install "pydantic>=2,<3" pytest "python-dotenv>=1,<2"
python -m pytest tests -q
python -m ingestion.ingest
```

At the prompt, paste a public repository URL. For a small first run, try the project itself.

```text
Enter repository URL : https://github.com/AamirrH/Verbatim
```

Run commands from the project root. The script clones into `repos/Verbatim/` relative to the working directory. Read the report in three parts.

- **INDEXED** lists files that passed the filter. Here, indexing means selecting files for chunking. No database rows are written.
- **SKIPPED** lists rejected files with reasons. Files under pruned directories never appear in either list.
- **TOTAL CHUNKS** counts nonblank chunks across all selected files. The script then prints the first chunk as a Python dictionary.

> Use a trusted repository without sensitive files. The current filter does not exclude every kind of credential file, and sample text is printed to the terminal. The checkout stays on disk under the Git-ignored `repos/` directory.

## How ingestion works

```mermaid
flowchart TD
    URL["Repository URL"] --> Clone["clone_url"]
    Clone --> Exists{"Destination exists?"}
    Exists -->|Yes| Walk["walk_repo"]
    Exists -->|No| Git["Shallow Git clone"]
    Git --> Walk
    Walk --> Prune["Prune ignored directories"]
    Prune --> Filter{"should_index for each file"}
    Filter -->|Reject| Skip["Record relative path and reason"]
    Filter -->|Accept| Chunk["chunk_files"]
    Chunk --> Window["Read overlapping line ranges"]
    Window --> Keep["Keep nonblank chunks with source locations"]
    Keep --> Report["Print counts and a sample"]
    Skip --> Report
```

All four functions live in [ingest.py](ingestion/ingest.py). The pipeline uses plain Python so each stage can be inspected and tested independently.

### 1. Clone and walk

`clone_url` runs `git clone --depth 1` to fetch a shallow checkout. If the destination exists, the function reuses it without fetching updates. `walk_repo` uses `os.walk` and removes ignored directories from the traversal before descending into them.

The walker returns separate lists of accepted and rejected files. Each entry contains a path relative to the repository root and a reason. This keeps local machine paths out of the chunk data and distinguishes files such as `app.py` and `src/app.py`.

### 2. Filter files

`should_index` stops at the first matching rule. The ordering determines the reason displayed in the report.

| Check | Example | Result |
| --- | --- | --- |
| Ignored directory, handled by the walker | `.git`, `node_modules`, `.venv`, `build`, `dist`, `target` | Skip the entire subtree |
| Known lockfile name | `package-lock.json`, `poetry.lock`, `Cargo.lock` | `lockfile` |
| Excluded final extension, case-insensitive | `logo.PNG`, `archive.zip`, `font.woff2` | `extension-file` |
| Zero bytes | Empty `app.py` | `empty` |
| More than 200,000 bytes | A 200,001-byte file | `too large (200001 bytes)` |
| Null byte in the first 1,024 bytes | A PNG renamed to `notes.txt` | `binary content` |
| All checks pass | `README.md`, `LICENSE`, `src/app.py` | `ok` |

The size limit is inclusive. The null-byte check is a heuristic and can miss binary content beyond the sampled prefix. A whitespace-only file can pass this filter and still produce zero chunks.

### 3. Split text without losing line numbers

`chunk_files` reads UTF-8 text with replacement for invalid bytes. The default window holds **50 lines** and shares **10 lines** with the next window. Each step advances by `50 - 10 = 40` lines. Overlap keeps nearby context available when a definition or comment crosses a boundary.

For a 120-line file, the three windows look like this.

```text
Source lines    1–40      41–50     51–80     81–90     91–120
               ───────── ───────── ───────── ───────── ─────────
Chunk 1        █████████ █████████                                1–50
Chunk 2                  █████████ █████████ █████████           41–90
Chunk 3                                      █████████ █████████ 81–120
```

The last window stops at the end of the file. Whitespace-only windows are skipped without renumbering later lines. Each file starts again at line 1.

### 4. Represent a chunk

The chunker currently returns dictionaries. [models/chunk.py](models/chunk.py) defines the Pydantic models used by the tests to validate them. Here is an illustrative chunk from a two-line file.

```json
{
  "file_path": "src/app.py",
  "start_line": 1,
  "end_line": 2,
  "text": "def greet():\n    return 'hello'\n"
}
```

Both endpoints are **1-based and inclusive**, so this chunk maps to `src/app.py:1-2`. `Chunk` requires a positive start line and an end line at or after it. `RetrievedChunk` extends that model with a floating-point `distance` for search results.

## Build an index

### 1. Set up the database and model

From the activated virtual environment, install the additional dependencies for storage and retrieval.

```sh
python -m pip install sentence-transformers "psycopg[binary]" pgvector numpy "python-dotenv>=1,<2"
```

Create a private `.env` at the project root using [.env.example](.env.example) as a template. Keep it out of Git. [core/config.py](core/config.py) gives explicit process variables priority and caches file settings. Restart Python after changing them.

| Variable | Used by | Value |
| --- | --- | --- |
| `POSTGRES_PASSWORD` | Docker Compose | Local PostgreSQL password |
| `DATABASE_URL` | Storage and retrieval | `postgresql://postgres:<encoded-password>@localhost:5432/vectordb` |
| `OPENROUTER_API_KEY` | Answer generation | Private key, needed only for a live model request |
| `OPENROUTER_MODEL` | Answer generation | Optional model ID, defaults to `openai/gpt-4.1-nano` |

Use the same password in both database settings. URL-encode special characters in the connection URL. The [Compose service](docker-compose.yml) expects an external volume named `pgdata`. For a fresh setup, start Docker and run the following commands.

```sh
docker volume create pgdata
docker compose up -d db
docker compose exec db pg_isready -U postgres -d vectordb
```

Wait for PostgreSQL to accept connections. The container runs [storage/schema.sql](storage/schema.sql) only when it initializes an empty volume. An existing volume keeps its data, schema and password. Use a dedicated development volume.

### 2. Run the full pipeline

From the project root, try local search first. This downloads MiniLM on first use and prints the top two excerpts. It needs no OpenRouter key.

```sh
python main.py https://github.com/AamirrH/Verbatim "Where are binary files filtered?" --search-only -k 2
```

For a cited answer, install the OpenAI client with `python -m pip install openai` and set `OPENROUTER_API_KEY` in your private `.env`. **Answer mode sends the question and selected code excerpts to OpenRouter and may use paid credits.** Only index repositories you trust and are authorized to share.

```sh
python main.py https://github.com/AamirrH/Verbatim "How does chunk overlap work?" --reuse-index
```

Run `python main.py` to enter the URL and question interactively. Add `--search-only` for interactive local search. Use `-k` to set the number of sources (default 5).

By default, each run creates a fresh temporary checkout and **replaces the stored chunks for that URL**. An empty checkout leaves the old index intact. Use `--reuse-index` for follow-up questions without cloning or embedding the files again. The CLI removes a trailing slash and `.git` from the URL before indexing or searching. Run `python main.py --help` for all options.

### Optional manual indexing

Run the following in a Python session from the project root. It reuses the checkout from the quick start or clones it if missing. Review the checkout for sensitive files before storing or sharing any excerpts.

**Re-indexing replaces every stored chunk for the exact URL in one transaction.** An empty list would clear an existing index, so this example stops if it finds no usable content.

```python
from ingestion.ingest import chunk_files, clone_url, walk_repo
from storage.store import store_chunks

url = "https://github.com/AamirrH/Verbatim"
root = clone_url(url, "repos/Verbatim")
indexed, skipped = walk_repo(root)
chunks = [
    chunk
    for relative_path, _ in indexed
    for chunk in chunk_files(root / relative_path, relative_path)
]

if not chunks:
    raise ValueError("No usable chunks found. Check the checkout before re-indexing.")

print(f"Stored {store_chunks(url, chunks)} chunks.")
```

[The shared encoder](embeddings/encoder.py) loads `all-MiniLM-L6-v2` on import and may download it on first use. It encodes text in batches of 64. Each `repos` row has a unique URL. Its `chunks` rows contain a relative path, inclusive line range, source text and a 384-dimensional vector.

## Search an indexed repository

Use the same `DATABASE_URL` and exact repository URL you used with `store_chunks`. Running ingestion alone does not populate the database.

```sh
python -m retrieval.vector_search https://github.com/AamirrH/Verbatim "Where are binary files filtered?"
```

The search CLI embeds the question with the same MiniLM model used for indexing. PostgreSQL ranks chunks from the requested URL by cosine distance (`<=>`). The CLI prints up to five matches with line ranges and distances. Smaller values indicate closer matches. Unknown or empty repositories produce no output. To change the limit or use the source text, call `retrieve` directly.

```python
from retrieval.vector_search import retrieve

hits = retrieve("https://github.com/AamirrH/Verbatim", "Where are binary files filtered?", k=3)
for hit in hits:
    print(f"{hit.file_path}:{hit.start_line}-{hit.end_line}", hit.text)
```

## Answer a question with OpenRouter

After indexing, set `OPENROUTER_API_KEY` in your private `.env` and install the client with `python -m pip install openai`. Verbatim uses the OpenAI Python client to send Chat Completions requests to [OpenRouter](https://openrouter.ai/docs/quickstart).

**Live requests send your question and retrieved source excerpts to OpenRouter and may spend credits.** Only use code you are authorized to share.

```sh
python -m generation.answer https://github.com/AamirrH/Verbatim "Where are binary files filtered?"
```

The CLI prints the answer followed by all retrieved sources with distances. In Python, `generation.answer.answer(repo_url, question, k=5)` returns a dictionary containing `answer` and `sources`.

- If retrieval finds no chunks, Verbatim returns `No indexed content found for this repo.` with an empty source list and skips the provider call.
- If the model cannot find support in the excerpts, the prompt asks it to reply `I couldn't find this in the repository.` The retrieved evidence stays available for review.
- Other replies require a citation such as `[ingestion/ingest.py:41-90]`. The response checker rejects empty or truncated answers and recognized citation labels outside the retrieved set. It cannot determine whether each cited passage supports the claim.

The [prompt builder](generation/prompt.py) labels the retrieved excerpts in rank order. The [response checker](generation/response.py) raises `InvalidAnswerError` for unusable replies. A valid label shows where to look. Read the cited code to verify the claim.

## Roadmap

| Planned work | Goal |
| --- | --- |
| FastAPI | Expose `POST /repos` for indexing and `POST /ask` for questions |
| Retrieval evaluation | Use a golden set of questions and expected locations to measure recall@k and mean reciprocal rank |
| Hybrid search | Combine PostgreSQL full-text search and vector rankings with reciprocal rank fusion, then rerank with a cross-encoder |
| Code-aware chunking | Respect function boundaries and MiniLM's 256-token limit. Dense 50-line windows can be truncated during embedding today |
| Background ingestion and streaming | Queue ingestion with arq and Redis, then stream answers with server-sent events |
| Multi-tenancy and operations | Add tenant-level isolation, tracing, CI and deployment |

Today, the URL selects a repository. It does not enforce access control between users.

## Project layout

```text
Verbatim/
|-- main.py                       Interactive and command-line pipeline
|-- core/config.py                Project configuration and environment overrides
|-- ingestion/ingest.py           CLI, repository processing and chunking
|-- embeddings/encoder.py         Shared MiniLM encoder
|-- storage/
|   |-- store.py                  Transactional replacement of repository chunks
|   +-- schema.sql                PostgreSQL tables and pgvector extension
|-- generation/                   Prompt, OpenRouter answer CLI and citation checks
|-- retrieval/vector_search.py    Repository-scoped search and citation CLI
|-- models/chunk.py               Chunk and RetrievedChunk schemas
|-- examples/file_handling.py     Standalone file-handling exercise
|-- tests/
|   |-- postgres.py               Disposable PostgreSQL fixtures
|   |-- test_config.py            Configuration and secret isolation tests
|   |-- ingestion/                File selection, cloning and chunking
|   |-- embeddings/               Offline encoder checks
|   |-- generation/               Offline answer tests and pgvector integration
|   |-- retrieval/                Search unit tests and pgvector regressions
|   +-- storage/                  Storage tests and Docker integration tests
|-- docker-compose.yml            Local PostgreSQL service
|-- .env.example                  Configuration placeholders
+-- README.md
```

## Running focused tests

The tests use temporary files and mock Git cloning. Answer tests mock the OpenAI client and embedding model, including in the Docker suite. The default suite runs offline and skips Docker tests.

```sh
python -m pytest tests -v
python -m pytest tests/ingestion/test_file_processing.py -v
python -m pytest tests/ingestion/test_chunking.py -v
python -m pytest tests/retrieval -v
python -m pytest tests/generation -v
python -m pytest tests -k "overlap" -v
```

For integration tests, install `numpy`, `pgvector` and `psycopg[binary]`, then start Docker. The tests use a disposable pgvector container with isolated storage and a random loopback port. The first run may pull the image. The test switch still uses its original name, `ASKREPO_TEST_POSTGRES`. Set it in the shell, outside `.env`.

```powershell
$env:ASKREPO_TEST_POSTGRES = "1"
python -m pytest tests -q
```

On macOS or Linux, run `ASKREPO_TEST_POSTGRES=1 python -m pytest tests -q`.

## Known limitations

- **Repository identity.** The full URL is the database key. After a rename, index the new URL before querying it. An index stored under a previous URL remains separate.
- **Empty preview.** The standalone `python -m ingestion.ingest` preview raises `IndexError` when it tries to print the first sample from an empty result. The main CLI handles this case.
- **Preview checkout reuse.** The standalone ingestion preview reuses the last URL component as its directory. Repeated runs can read older files or a repository with the same name. The main CLI uses a fresh checkout.
- **Memory use.** The CLI collects all chunks in memory before printing the summary. Start with a small repository.
