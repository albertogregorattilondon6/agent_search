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

# Query using a prompt
query_it = input("Enter a search query [IT]: ").strip()
query_en = input("Enter a search query [EN]: ").strip()

################################################################################
# Setup Input/Output files
################################################################################
# YouTube input channels file
ROOT_DIR = Path(__file__).resolve().parent.parent
output_dir = ROOT_DIR / "resources"
input_file = output_dir / "yt_channels_2.csv"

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
# logfile.write(datetime.now().strftime("%d/%m/%Y %H:%M:%S") + "|" + query + "\n")

# Read the YouTube channels from the file and call the YouTube search function for each channel
with open(input_file, newline='', encoding="utf-8") as yt_file:
    outfile = open(yt_results, 'a', newline='', encoding="utf-8")

    csv_reader = csv.reader(yt_file)
    next(csv_reader, None)  # Skip the header row

    for row in csv_reader:
        if row[1] == 'it':
            search_youtube(channel_handle=row[0], query=query_it, outfile=outfile)
        if row[1] == 'en':
            search_youtube(channel_handle=row[0], query=query_en, outfile=outfile)

    outfile.close()

# logfile.close()

print('yt_results.csv file created successfully in the output directory.')

# with open(input_file, 'r', newline='', encoding='utf-8') as infile:
#     csv_reader = csv.reader(infile)
#
#     next(csv_reader, None)      # Skip the header row
#     for row in csv_reader:
#         print(row[1])