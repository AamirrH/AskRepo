from pathlib import Path
 
current_dir = Path.cwd()

pathObject = Path("D:/Kiroween/Aamir.jpg")
print(pathObject)
print(f"The path of the current directory is {current_dir}")


print("""...........FOLDER PROCESSING EXAMPLE...........""")


import os

for root, dirs, files in os.walk("D:/RepoQ&A/test1"):
    print(f"Current folder: {root}")
    print(f"Subfolders: {dirs}")
    print(f"Files: {files}")


