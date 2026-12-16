import urllib.parse
import yt_dlp
import csv
from datetime import datetime
from pathlib import Path

################################################################################
# Query management
################################################################################
# Hardcoded query
# query = "digiuno intermittente, intermittent fasting"
0
# Query using a prompt
query = input("Enter a search query: ").strip()
while not query:
    query = input("Enter a search query: ").strip()

encoded_query = urllib.parse.quote(query)
################################################################################
# Setup Input/Output files
################################################################################
# YouTube input channels file
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "resources"
input_file = output_dir / "yt_channels.txt"

# CSV output file to export the results and log file
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "output"
yt_results = output_dir / "yt_results.csv"
log_file = output_dir / "log.txt"

# Open CSV output file to add the header
with open(yt_results, 'w', newline='', encoding='utf-8') as outfile:
    writer = csv.writer(outfile)
    headers = ["YT_Channel", "Title", "Release_Year", "URL", "Export"]
    writer.writerow(headers)

# Open the log file

################################################################################
def search_youtube(channel_handle, query, outfile):
    encoded_query = urllib.parse.quote(query)
    channel_url = f"https://www.youtube.com/{channel_handle}/search?query={encoded_query}"
    print(f'Searching YouTube channel: {channel_handle} with query: {query}')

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
                # print(entry)
                row = [
                    channel_handle,
                    entry.get("title"),
                    entry.get("release_year"),
                    entry.get("url"),
                ]
                writer.writerow(row)
                # logfile.write(str(row) + "\n")  # this converts each line returned into a string

################################################################################
## MAIN
################################################################################
# Open the log file
# logfile = open(log_file, 'a', newline='', encoding="utf-8")
# logfile.write(datetime.now().strftime("%d/%m/%Y %H:%M:%S") + "|" + query +"\n")

# Read the YouTube channels from the file and call the YouTube search function for each channel
with open(input_file, newline='', encoding="utf-8") as file:
    outfile = open(yt_results, 'a', newline='', encoding="utf-8")
    for line in file:
        line = line.strip()
        if line:
            # print(line)
            search_youtube(channel_handle=line, query=query, outfile=outfile)

    outfile.close()

# logfile.close()

print('yt_results.csv file created successfully in the output directory.')