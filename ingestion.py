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
                   check=True)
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
            

if __name__ == "__main__":                           # runs only when you do `python ingest.py ...`, not on import
    url = input("Enter repository URL : ")                               # first argument after the script name = the repo URL
    root = clone_url(url, "repos/" + url.rstrip("/").split("/")[-1])   # folder name = last part of the URL
    indexed, skipped = walk_repo(root)

    print(f"\nINDEXED ({len(indexed)})")
    for rel, _ in indexed:
        print("  ", rel)
    print(f"\nSKIPPED ({len(skipped)})")
    for rel, reason in skipped:
        print("  ", rel, "->", reason)





    
