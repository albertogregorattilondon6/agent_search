import urllib.parse
import yt_dlp
import openpyxl
from pathlib import Path

# channel_handle = "@francescociulla"
# query = "docker tutorial"
# channel_handle = "@drekberg"
query = "vitamina d"
encoded_query = urllib.parse.quote(query)

# YouTube input channels file
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "resources"
input_file = output_dir / "yt_channels.txt"

# Excel output file to export the results
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "output"
yt_results = output_dir / "yt_results.xlsx"

def search_youtube(channel_handle, query):
    encoded_query = urllib.parse.quote(query)
    print(channel_handle)
    print(encoded_query)
    channel_url = f"https://www.youtube.com/{channel_handle}/search?query={encoded_query}"

    ydl_opts = {
        "extract_flat": True,
        "quiet": True,
        "playlistend": 5,  # Limit to top 5 results
    }

    with open(yt_results, 'a') as outfile:
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = "yt_results"

        # Write headers
        headers = ["YT_Channel", "Title", "Release_Year", "URL", "Export"]
        sheet.append(headers)

    # Search YouTube channel and write results to the Excel file
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
      info = ydl.extract_info(channel_url, download=False)
      for entry in info.get("entries", []):
        if not entry:
          continue

        print(entry)
        row = [
            channel_handle,
            entry.get("title"),
            entry.get("release_year"),
            entry.get("url"),
        ]
        sheet.append(row)

    workbook.save("yt_results.xlsx")
    # outfile.close()
    # print('yt_results.xlsx file created successfully in the output directory.')


## MAIN

# Delete the existing yt_results.xlsx file if it exists
# try:
#     yt_results.unlink()
# except OSError:
#     print("File yt_results.xlsx does not exist")

# Read the YouTube channels from the file and call the YouTube search function for each channel
with open(input_file, encoding="utf-8") as file:
    for line in file:
        line = line.strip()
        if line:
            print(line)
            search_youtube(channel_handle=line, query=query)

# yt_results.close()