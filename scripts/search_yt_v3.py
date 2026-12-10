import urllib.parse
import yt_dlp
import csv
from pathlib import Path


query = "vitamina d"
encoded_query = urllib.parse.quote(query)

# YouTube input channels file
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "resources"
input_file = output_dir / "yt_channels.txt"

# CSV output file to export the results
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "output"
yt_results = output_dir / "yt_results.csv"

# Open CSV output file to add the header
with open(yt_results, 'w', newline='', encoding='utf-8') as outfile:
    writer = csv.writer(outfile)
    headers = ["YT_Channel", "Title", "Release_Year", "URL", "Export"]
    writer.writerow(headers)


def search_youtube(channel_handle, query, outfile):
    encoded_query = urllib.parse.quote(query)
    # print(channel_handle)
    # print(encoded_query)
    channel_url = f"https://www.youtube.com/{channel_handle}/search?query={encoded_query}"

    ydl_opts = {
        "extract_flat": True,
        "quiet": True,
        "playlistend": 5,  # Limit to top 5 results
    }

    # Search YouTube channel and write results to the CSV file
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        writer = csv.writer(outfile)
        info = ydl.extract_info(channel_url, download=False)
        for entry in info.get("entries", []):
            if not entry:
                continue
            
            # Check if entry has a title to prevent writing empty rows
            if entry.get("title"):
                print(entry)
                row = [
                    channel_handle,
                    entry.get("title"),
                    entry.get("release_year"),
                    entry.get("url"),
                ]
                writer.writerow(row)

##############################################
## MAIN
##############################################
# Read the YouTube channels from the file and call the YouTube search function for each channel
with open(input_file, newline='', encoding="utf-8") as file:
    outfile = open(yt_results, 'a', newline='', encoding="utf-8")
    for line in file:
        line = line.strip()
        if line:
            # print(line)
            search_youtube(channel_handle=line, query=query, outfile=outfile)

    outfile.close()

print('yt_results.csv file created successfully in the output directory.')