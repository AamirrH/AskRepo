# AskRepo

AskRepo turns a GitHub repository into **searchable units of code with source locations**. The goal is to answer questions about a codebase and give readers a file and line range they can check for themselves.

**AskRepo can answer questions about an indexed repository.** The CLI clones a repository, filters files and prints a sample chunk. The storage module separately embeds chunks and writes them to PostgreSQL. Vector search returns ranked citations for one stored repository. The answer CLI uses OpenRouter. The HTTP API is planned.

For example, a developer might ask *“Where does AskRepo reject binary files?”* An example answer is *“The file filter checks the first 1,024 bytes for a null byte and skips the file if it finds one (`ingestion/ingest.py:55-57`).”* The [source check](ingestion/ingest.py#L55-L57) exists today.

## Quick start

You need **Python 3.11+** and **Git** on your PATH. The ingestion CLI uses the Python standard library. The tests also use Pydantic v2 and pytest. The default offline tests and ingestion CLI need no database, model download, or API key.

```sh
git clone https://github.com/AamirrH/AskRepo.git
cd AskRepo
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
Enter repository URL : https://github.com/AamirrH/AskRepo
```

The script clones into `repos/AskRepo/` relative to the working directory. Read the report in three parts.

- **INDEXED** lists files that passed the filter. Here, indexing means selecting files for chunking. No database rows are written.
- **SKIPPED** lists rejected files with reasons. Files under pruned directories never appear in either list.
- **TOTAL CHUNKS** counts nonblank chunks across all selected files. The script then prints the first chunk as a Python dictionary.

> Use a trusted repository without sensitive files. The current filter does not exclude every kind of credential file, and sample text is printed to the terminal. The checkout stays on disk under the Git-ignored `repos/` directory.

## How ingestion works today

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

## Embedding and storage

Install the storage dependencies in the active environment.

```sh
python -m pip install sentence-transformers "psycopg[binary]" pgvector numpy "python-dotenv>=1,<2"
```

Set `POSTGRES_PASSWORD` for Compose and `DATABASE_URL` for Python in the project-root `.env`. Use [.env.example](.env.example) only as a template. Use matching credentials and URL-encode special characters in the connection URL. An existing database retains its original password.

Compose expects an external Docker volume named `pgdata`. For a fresh setup, create it with `docker volume create pgdata` and run `docker compose up -d db`. PostgreSQL runs [storage/schema.sql](storage/schema.sql) on first initialization of an empty volume.

- `from embeddings.encoder import embed` loads MiniLM on first module import. The model may download on first use. Pass a list of strings to encode in batches of 64.
- `from storage.store import store_chunks` exposes `store_chunks(repo_url, chunks)`. Pass the dictionaries from the chunker. This **replaces all stored chunks for that URL** in a transaction, including when the input list is empty. The return value is the input chunk count.

## Search an indexed repository

Use the same `DATABASE_URL` and exact repository URL you used with `store_chunks`. Running ingestion alone does not populate the database.

```sh
python -m retrieval.vector_search https://github.com/AamirrH/AskRepo "Where are binary files filtered?"
```

The CLI prints up to five ranked citations with cosine distances. Smaller values indicate closer matches. Unknown or empty repositories produce no output. To change the limit or use the source text, call `retrieve` directly.

```python
from retrieval.vector_search import retrieve

hits = retrieve("https://github.com/AamirrH/AskRepo", "Where are binary files filtered?", k=3)
for hit in hits:
    print(f"{hit.file_path}:{hit.start_line}-{hit.end_line}", hit.text)
```

## Answer a question with OpenRouter

Start with a stored repository and the dependencies from **Embedding and storage**. Install the Python client with `python -m pip install openai`. The client sends Chat Completions requests to [OpenRouter](https://openrouter.ai/docs/quickstart).

Add the following settings to the project-root `.env`. Explicit process environment variables take precedence. Restart Python after editing the file because settings are cached. Keep real credentials out of `.env.example` and Git.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | The same database used when indexing the repository |
| `OPENROUTER_API_KEY` | Your private OpenRouter key |
| `OPENROUTER_MODEL` | Optional provider/model ID, default `openai/gpt-4.1-nano` |

**Live requests send your question and retrieved source excerpts to OpenRouter and may spend credits.** Only use code you are authorized to share.

```sh
python -m generation.answer https://github.com/AamirrH/AskRepo "Where are binary files filtered?"
```

The CLI prints the answer followed by all retrieved sources with distances. In Python, `generation.answer.answer(repo_url, question, k=5)` returns a dictionary containing `answer` and `sources`.

- No hits returns an empty source list without calling the provider.
- If the model cannot find support in the excerpts, the prompt asks it to reply `I couldn't find this in the repository.` The retrieved evidence stays available for review.
- Other replies require a citation such as `[ingestion/ingest.py:41-90]`. The response checker rejects empty or truncated answers and recognized citation labels outside the retrieved set. It cannot determine whether each cited passage supports the claim.

## Planned question-answering architecture

AskRepo uses retrieval-augmented generation (RAG). Ingestion prepares the source evidence. Each question retrieves relevant excerpts from the selected repository and passes them to a language model with their citation labels.

```mermaid
flowchart LR
    subgraph Indexing
        Repo["POST /repos"] --> Worker["Ingestion worker"]
        Worker --> Chunks["Filter and chunk"]
        Chunks --> Embed["Embed chunks"]
        Embed --> DB[("PostgreSQL + pgvector")]
    end
    subgraph Retrieval
        Ask["POST /ask"] --> Query["Question and repo scope"]
        Query --> Vector["Vector search"]
        Query --> Text["Full-text search"]
        DB --> Vector
        DB --> Text
        Vector --> Fusion["Reciprocal rank fusion"]
        Text --> Fusion
        Fusion --> Rank["Cross-encoder reranking"]
    end
    Rank --> Context["Excerpts with file and line labels"]
    Context --> Answer["Grounded answer with citations or not found"]
```

### Storage and retrieval

- **Storage.** A `repos` row identifies the repository. Its `chunks` rows hold the relative path, line range, text, and a 384-dimensional embedding. Re-indexing replaces the old chunks for that repository to avoid duplicates.
- **Semantic search.** Sentence Transformers encodes chunks and questions with the same `all-MiniLM-L6-v2` model. PostgreSQL with pgvector ranks candidates by cosine distance (`<=>`). Smaller distances indicate closer matches.
- **Keyword search.** PostgreSQL full-text search will provide a second candidate list for terms such as function names. Reciprocal rank fusion will combine the two lists using rank positions, avoiding a direct comparison of unlike scores.
- **Reranking and answers.** A cross-encoder will score each shortlisted excerpt against the question. The answer generator will receive the best excerpts and their source labels. When the evidence is insufficient, it should say the answer was not found in the repository.

**Why chunking will change.** The embedding model truncates inputs beyond 256 tokens. Fifty lines of dense code can exceed that limit. A later chunker will account for token length and function or class boundaries while preserving the original line ranges.

### Technology roadmap

| Area | Technology | Role |
| --- | --- | --- |
| Available now | Python, Git, pathlib, subprocess | Local cloning, file traversal, filtering, chunking |
| Available now | Pydantic v2, pytest | Data validation and offline tests |
| Persistence | PostgreSQL, pgvector, psycopg v3 | Store chunks and run repository-scoped searches |
| Search | Sentence Transformers, PostgreSQL full-text search | Semantic and lexical retrieval |
| API | FastAPI, Pydantic, server-sent events | Accept repositories and questions, stream answers |
| Background work | arq, Redis | Run ingestion outside the HTTP request |
| Operations | Docker Compose, GitHub Actions, Railway | Local services, continuous integration, deployment |
| Observability | Langfuse / OpenTelemetry | Trace retrieval and answer generation |

The next retrieval milestone is evaluation. A golden set of questions and expected source locations will measure **recall@k** (how much relevant evidence appears in the first `k` results) and **mean reciprocal rank** (how early the first relevant result appears). These measurements will guide changes to chunking, hybrid search, and reranking. Multi-tenant isolation will also require tenant-scoped storage and queries before shared use.

## Project layout

```text
AskRepo/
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

The tests create temporary files and mock Git cloning. Answer tests mock the OpenAI client and embedding model, including in the Docker suite. The default suite runs offline and skips Docker tests.

```sh
python -m pytest tests -v
python -m pytest tests/ingestion/test_file_processing.py -v
python -m pytest tests/ingestion/test_chunking.py -v
python -m pytest tests/retrieval -v
python -m pytest tests/generation -v
python -m pytest tests -k "overlap" -v
```

For integration tests, install `numpy`, `pgvector` and `psycopg[binary]`, then start Docker. The tests use a disposable pgvector container with isolated storage and a random loopback port. The first run may pull the image.

```powershell
$env:ASKREPO_TEST_POSTGRES = "1"
python -m pytest tests -q
```

## Known CLI limitations

- **Empty results.** If all files are filtered or all windows are blank, the CLI prints `TOTAL CHUNKS: 0` and then raises `IndexError` while printing the first sample. The chunker itself returns an empty list.
- **Checkout reuse.** The destination uses the last URL component. Two repositories with the same name can share a destination, and a repeated run can read an older checkout. Check the local folder before relying on the output.
- **Memory use.** The CLI collects all chunks in memory before printing the summary. Start with a small repository.
