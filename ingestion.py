import subprocess, tempfile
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