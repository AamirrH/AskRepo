from pathlib import Path
 
current_dir = Path.cwd()

pathObject = Path("D:/Kiroween/Aamir.jpg")
print(pathObject.stat())
print(f"The path of the current directory is {current_dir}")


