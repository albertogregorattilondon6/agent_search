import csv
import subprocess
import sys
from pathlib import Path

from nicegui import run, ui


ROOT_DIR = Path(__file__).resolve().parent.parent
CHANNELS_FILE = ROOT_DIR / "resources" / "yt_channels_2.csv"
SEARCH_SCRIPT = ROOT_DIR / "scripts" / "search_yt_v4.py"
RESULTS_FILE = ROOT_DIR / "output" / "yt_results.csv"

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

## Page Title
ui.label("YouTube channel search").classes("text-h5")

## Search Form
query_it = ui.input("Italian search query", placeholder="Enter a topic in Italian")
query_en = ui.input("English search query", placeholder="Enter a topic in English")

## YT channel table
ui.table(
    columns=[
        {"name": "channel", "label": "Channel", "field": "channel", "align": "left"},
        {"name": "language", "label": "Language", "field": "language", "align": "left"},
    ],
    rows=channel_rows,
    row_key="channel",
).style("width: fit-content; max-width: 100%;")
status = ui.label()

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

##Results table
ui.label("Search Results").classes("text-h5")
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

ui.run(title="YouTube channel search")
