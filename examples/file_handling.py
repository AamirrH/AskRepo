from pathlib import Path
 
current_dir = Path.cwd()

example_path = Path(__file__).resolve()
print(example_path)
print(f"The path of the current directory is {current_dir}")


print("""...........FOLDER PROCESSING EXAMPLE...........""")
import os
## Goes to the current root folder -> identifies subfolders and files of the root folder, chooses one of the subfolder -> repeats whole process again
for root, dirs, files in os.walk(example_path.parent):
    print(f"Current folder: {root}")
    print(f"Subfolders: {dirs}")
    print(f"Files: {files}")

print("""..........FILE READING EXAMPLES...............""")
with open(example_path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()   # list of lines, each still ending with "\n"
print(lines)


