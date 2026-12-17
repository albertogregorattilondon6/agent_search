import csv
import subprocess
import webbrowser
import time
import sys
from pathlib import Path
from nicegui import app, run, ui

# Set up paths for input/output files and scripts
ROOT_DIR = Path(__file__).resolve().parent.parent
CHANNELS_FILE = ROOT_DIR / "resources" / "yt_channels_2.csv"
RESULTS_FILE = ROOT_DIR / "output" / "yt_results.csv"
SEARCH_SCRIPT = ROOT_DIR / "scripts" / "search_yt_v4.py"


with CHANNELS_FILE.open(newline="", encoding="utf-8") as channels_file:
    channel_reader = csv.reader(channels_file)
    next(channel_reader, None)
    channel_rows = [
        {"channel": row[0].strip(), "language": row[1].strip()}
        for row in channel_reader
    ]

with RESULTS_FILE.open(newline="", encoding="utf-8") as results_file:
    results_reader = csv.reader(results_file)
    next(results_reader, None)
    results_rows = [
        {
            "channel": row[0].strip(),
            "title": row[1].strip(),
            "release_year": row[2].strip(),
            "url": row[3].strip(),
            # "export": row[4].strip(),
        }
        for row in results_reader
    ]

# def load_results():
#     with RESULTS_FILE.open(newline="", encoding="utf-8") as results_file:
#         results_reader = csv.reader(results_file)
#         next(results_reader, None)
#         return [
#             {
#                 "channel": row[0].strip(),
#                 "title": row[1].strip(),
#                 "release_year": row[2].strip(),
#                 "url": row[3].strip(),
#                 # "export": row[4].strip(),
#             }
#             for row in results_reader
#         ]

# results_rows = load_results()

## Page Title
ui.label("My YouTube Channels Search").classes("text-h5")

## Search Form
query_it = ui.input("Enter a topic in Italian", placeholder="Enter a topic in Italian")
query_en = ui.input("Enter a topic in English", placeholder="Enter a topic in English")

ui.html("<br>")

## Display YouTube channel table
ui.table(
    columns=[
        {"name": "channel", "label": "Channel", "field": "channel", "align": "left"},
        {"name": "language", "label": "Language", "field": "language", "align": "left"},
    ],
    rows=channel_rows,
    row_key="channel",
).style("width: fit-content; max-width: 100%;")
status = ui.label()

# Search button
search_button = ui.button("Search")

async def submit_search():
    italian_query = (query_it.value or "").strip()
    english_query = (query_en.value or "").strip()
    if not italian_query or not english_query:
        ui.notify("Enter both search queries.", type="warning")
        return

    search_button.disable()
    status.set_text("Searching YouTube channels...")
    try:
        await run.io_bound(
            subprocess.run,
            [
                sys.executable,
                str(SEARCH_SCRIPT),
                "--query-it",
                italian_query,
                "--query-en",
                english_query,
            ],
            cwd=str(ROOT_DIR),
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        details = error.stderr.strip() or error.stdout.strip() or str(error)
        status.set_text(f"Search failed: {details}")
        ui.notify("Search failed. See the message on the page.", type="negative")
    else:
        status.set_text(f"Search complete. Results saved to {ROOT_DIR / 'output' / 'yt_results.csv'}.")
        ui.notify("Search complete.", type="positive")
    finally:
        search_button.enable()

search_button.on("click", submit_search)

ui.html("<br>")

##Results table
ui.label("Search Results").classes("text-h5")
refresh_results_button = ui.button("Refresh results", icon="refresh")
open_all_results_button = ui.button("Open all YouTube videos", icon="open_in_new")

results_table = ui.table(
    columns=[
        {"name": "channel", "label": "Channel", "field": "channel", "align": "left"},
        {"name": "title", "label": "Title", "field": "title", "align": "left"},
        {"name": "release_year", "label": "Release Year", "field": "release_year", "align": "left"},
        {"name": "url", "label": "URL", "field": "url", "align": "left"},
        {"name": "open_url", "label": "Open", "field": "url", "align": "center", "sortable": False},
        # {"name": "export", "label": "Export", "field": "export", "align": "left"},
    ],
    rows=results_rows,
    row_key="channel",
).style("width: fit-content; max-width: 100%;")

results_table.add_slot(
    "body-cell-open_url",
    """
    <q-td :props="props">
        <q-btn icon="open_in_new" flat round dense
           :href="props.row.url" target="_blank"
           rel="noopener noreferrer"
           aria-label="Open result in a new tab" />
    </q-td>
    """,
)

# Function to refresh the results table
def refresh_results():
    try:
        # results_table.rows = load_results()
        results_table.update()
    except (OSError, csv.Error, IndexError) as error:
        ui.notify(f"Could not refresh results: {error}", type="negative")
        return
    ui.notify("Results refreshed.", type="positive")

refresh_results_button.on("click", refresh_results)

# Function to open results in Firefox
def open_results_in_firefox2():
    browser = webbrowser.get("firefox")

    with RESULTS_FILE.open(newline="", encoding="utf-8") as yt_videos:
        csv_reader = csv.reader(yt_videos)
        for row in csv_reader:
            url = row[3].strip()
            if url:
                browser.open_new_tab(url)
                time.sleep(2)  # Optional: Add a delay between opening tabs to avoid overwhelming the browser


open_all_results_button.on("click", open_results_in_firefox2)

#################################################################################################
# Main function to run the NiceGUI app
#################################################################################################
# @app.on_startup
# def open_ui_in_firefox():
#     subprocess.Popen(["firefox.exe", "--new-window", "http://192.168.1.173:8080"])
#
#
# ui.run(title="YouTube channel search", show=False)

ui.run(host="0.0.0.0", port=8080, title="YouTube channel search", show=False)