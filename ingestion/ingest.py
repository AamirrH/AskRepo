import subprocess, tempfile
import os
import sys
from pathlib import Path ##  convert the file path from a string to a Path object


## clone-url starts a subprocess that performs the actual git clone function to a specified repository link
## url-> actual url to the repository, the user provides, dest -> where the user wants to clone the files locally (cloning needs space)

def clone_url(url : str, dest : str) -> Path :
    ## convert the destination path to an actual Path object.
    destination_path = Path(dest)
    if destination_path.exists():
        return destination_path
    # run an actual git command from the shell using a subprocess.
    # The subprocess clones a repository from github to the destination path specified 
    # using the following command : git clone --depth 1 repo-url target-destination
    subprocess.run(["git","clone","--depth","1",url,str(destination_path)],
                   check=True, timeout=120)
    return destination_path


# Including/Excluding what we want to index, or what we deem as useful.   
 
SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", ".next", "target"}
# folders we never enter: dependencies, build output, git internals. a set makes "is x in it?" checks fast

SKIP_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock", "Cargo.lock"}
# lockfiles: huge, auto-generated, useless to answer questions about the code

SKIP_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".pdf", ".zip",
             ".mp4", ".woff", ".woff2", ".ttf", ".exe", ".so", ".jar", ".class", ".pyc"}
# EXTS -> externals
# images, fonts, compiled files, archives: not readable text

MAX_BYTES = 200_000
# files bigger than ~200KB are almost always generated or minified; they'd pollute the index

## Indexing Function
def should_index(path: Path) -> tuple[bool,str]:
    if path.name in SKIP_FILES :
        return False,"lockfile"
    ## .suffix returns the FINAL FILE EXTENSION of a path, if any, else returns empty
    ## We do not want to index files such as images, audios, or any other media than actual code, so we return false
    if path.suffix.lower() in SKIP_EXTS:
        return False,"extension-file"
    ## Retrieve the file size
    size = path.stat().st_size 
    ## stat(): Calls the operating system's stat system call to fetch file metadata (such as permissions, timestamps, and size) without opening or reading the file's contents.
    ## st_size: Extracts the integer byte count from the returned os.stat_result object.
    if size == 0:
        return False, "empty"
    if size > MAX_BYTES:
        return False, f"too large ({size} bytes)"
    with open(path, "rb") as f:                      # "rb" = read raw bytes, not text
        if b"\0" in f.read(1024):                    # read first 1KB; a null byte almost never appears in text files
            return False, "binary content"           # catches binaries with no obvious extension
    return True, "ok"                                # passed every check, so index it

##    File Walk Function

## Take in the root path as an input
def walk_repo(root : Path):
    indexed,skipped =[],[]
    ## os.walk(root) Goes to the current root folder -> identifies subfolders and files of the root folder, chooses one of the subfolder -> repeats whole process again
    for current_dir,folder,file in os.walk(root):
        ## As we reach into the subfolder, we remove all the directories/folder mentioned in the SKIP_DIRS collection
        ## so that we do not process the files of those folders.
        folder[:]=[f for f in folder if f not in SKIP_DIRS]
        for name in file:
            path = Path(current_dir) / name              # build the full path of this file
            ok, reason = should_index(path)          # ask piece 3 for its verdict
            rel = path.relative_to(root)             # show "src/app.py" instead of "repos/test/src/app.py"
            (indexed if ok else skipped).append((rel, reason))   # put it in the right list
    return indexed, skipped

def chunk_files(path: Path, rel: Path, size: int = 50, overlap: int = 10) -> list[dict]:
    assert 0 <= overlap < size            # if overlap >= size, the step below is 0 or negative and the loop never ends

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()             # list of lines, each still ending with "\n"
    if not lines:                         # empty file: nothing to chunk
        return []

    chunks = []                           # the list we return
    step = size - overlap                 # how far the start moves each time (40 with the defaults)
    start = 0                             # 0-based index into `lines` where the current chunk begins

    while True:
        end = min(start + size, len(lines))   # exclusive end index; capped so the last chunk can't run past the file
        text = "".join(lines[start:end])      # slice is `size` lines; join with "" because each line keeps its "\n"

        if text.strip():                      # skip chunks that are only whitespace
            chunks.append({
                "file_path": str(rel),        # relative path, e.g. "src/app.py"
                "start_line": start + 1,      # convert 0-based index to a 1-based line number (the only place we convert)
                "end_line": end,              # exclusive 0-based end == inclusive 1-based end, so no change needed
                "text": text,
            })

        if end == len(lines):                 # this chunk reached the last line: stop, so no tiny duplicate chunk follows
            break
        start += step                         # slide the window forward, keeping `overlap` lines shared

    return chunks


MAX_FILES = 3000
MAX_CHUNKS = 12000


class IndexLimitError(ValueError):
    """The repository exceeds the synchronous indexing budget."""


def index_repo(url: str) -> int:
    # A fresh checkout avoids stale files and collisions between different owners.
    scratch = Path(__file__).resolve().parents[1] / "tmp"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        root = clone_url(url, str(Path(work) / "checkout"))
        indexed, _ = walk_repo(root)
        chunks = []
        count = 0
        for rel, _ in indexed:
            path = root / rel
            if path.is_symlink() or path.name.startswith(".env"):
                continue
            count += 1
            if count > MAX_FILES:
                raise IndexLimitError(f"Repository exceeds the limit of {MAX_FILES} files.")
            chunks.extend(chunk_files(path, rel))
            if len(chunks) > MAX_CHUNKS:
                raise IndexLimitError(f"Repository exceeds the limit of {MAX_CHUNKS} chunks.")

    # Empty replacements would erase the previous index.
    if not chunks:
        return 0

    from storage.store import store_chunks

    return store_chunks(url, chunks)


if __name__ == "__main__":
    url = input("Enter repository URL : ").strip().rstrip("/").removesuffix(".git")
    print(f"Stored {index_repo(url)} chunks.")
