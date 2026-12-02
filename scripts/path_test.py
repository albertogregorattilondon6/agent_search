# using pathlib
from pathlib import Path

# my_cwd = Path.cwd()
# print('current dir: ', my_cwd)
#
# script_dir = Path(__file__).parent
# print('script dir: ', script_dir)
#
# project_dir = script_dir.parent
# print('project dir: ', project_dir)

ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "resources"
input_file = output_dir / "yt_channels.txt"

with open(input_file, encoding="utf-8") as file:
    for line in file:
        line = line.strip()
        if line:
            print(line)
