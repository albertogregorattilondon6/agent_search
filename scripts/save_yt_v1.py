import csv
from datetime import datetime
from pathlib import Path
import subprocess

# csv file that contains YouTube videos
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "output"
yt_results = output_dir / "yt_results.csv"


# Open a Firefox window
firefox_path = r'firefox.exe'
profile_name = 'al'

subprocess.Popen([
    firefox_path,
    # "-P", "al",
    "--new-window",
    "https://youtube.com"
])

# Open the csv file that contains YouTube videos
row_count = 0
with open(yt_results, 'r', newline='', encoding='utf-8') as yt_results_file:
    reader = csv.DictReader(yt_results_file)
    for row in reader:
        if (str(row.get("Export"))).strip().lower() == "x":
            url = str(row.get("URL"))
            title = str(row.get("Title"))

            try:
                print("Opening " + url)
                print("Opening " + title)
                subprocess.Popen([firefox_path, "-new-tab", url])

            except Exception as exc:
                print("Failed to open " + title)

        row_count += 1

print("Finished to open videos")
