import argparse
import csv
import urllib.parse
from pathlib import Path

import yt_dlp


ROOT_DIR = Path(__file__).resolve().parent.parent
CHANNELS_FILE = ROOT_DIR / "resources" / "yt_channels_2.csv"
OUTPUT_FILE = ROOT_DIR / "output" / "yt_results.csv"


def search_youtube(channel_handle, query, outfile):
    encoded_query = urllib.parse.quote(query)
    channel_url = f"https://www.youtube.com/{channel_handle}/search?query={encoded_query}"
    print(f"Searching YouTube channel: {channel_handle} with query: {query}")

    ydl_opts = {
        "extract_flat": True,
        "quiet": True,
        "playlistend": 5,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        writer = csv.writer(outfile)
        info = ydl.extract_info(channel_url, download=False)
        for entry in info.get("entries", []):
            if entry and entry.get("title"):
                writer.writerow([
                    channel_handle,
                    entry.get("title"),
                    entry.get("release_year"),
                    entry.get("url"),
                ])


def run_search(query_it, query_en):
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as outfile:
        writer = csv.writer(outfile)
        writer.writerow(["YT_Channel", "Title", "Release_Year", "URL", "Export"])

    with CHANNELS_FILE.open(newline="", encoding="utf-8") as yt_file:
        with OUTPUT_FILE.open("a", newline="", encoding="utf-8") as outfile:
            csv_reader = csv.reader(yt_file)
            next(csv_reader, None)

            for row in csv_reader:
                if len(row) < 2:
                    continue
                if row[1] == "it":
                    search_youtube(channel_handle=row[0], query=query_it, outfile=outfile)
                elif row[1] == "en":
                    search_youtube(channel_handle=row[0], query=query_en, outfile=outfile)

    print(f"yt_results.csv file created successfully in {OUTPUT_FILE.parent}.")


def main():
    parser = argparse.ArgumentParser(description="Search configured YouTube channels.")
    parser.add_argument("--query-it", help="Italian search query")
    parser.add_argument("--query-en", help="English search query")
    args = parser.parse_args()

    query_it = args.query_it
    if query_it is None:
        query_it = input("Enter a search query [IT]: ").strip()

    query_en = args.query_en
    if query_en is None:
        query_en = input("Enter a search query [EN]: ").strip()

    run_search(query_it, query_en)


if __name__ == "__main__":
    main()
