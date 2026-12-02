import urllib.parse
import yt_dlp
import openpyxl
from pathlib import Path

# channel_handle = "@francescociulla"
# query = "docker tutorial"
channel_handle = "@drekberg"
query = "vitamin d"
encoded_query = urllib.parse.quote(query)

channel_url = f"https://www.youtube.com/{channel_handle}/search?query={encoded_query}"

ydl_opts = {
    "extract_flat": True,
    "quiet": True,
    "playlistend": 5,  # Limit to top 5 results
}

# Open an Excel file to export the results
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "output"
yt_results = output_dir / "yt_results.xlsx"

with open(yt_results, 'w') as outfile:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "yt_results"

    # Write headers
    headers = ["YT_Channel", "Title", "Release_Year", "URL", "Export"]
    sheet.append(headers)

with yt_dlp.YoutubeDL(ydl_opts) as ydl:
  info = ydl.extract_info(channel_url, download=False)
  for entry in info.get("entries", []):
    if not entry:
      continue

    row = [
        channel_handle,
        entry.get("title"),
        entry.get("release_year"),
        entry.get("url"),
    ]
    sheet.append(row)

workbook.save("yt_results.xlsx")
outfile.close()
print('yt_results.xlsx file created successfully in the output directory.')