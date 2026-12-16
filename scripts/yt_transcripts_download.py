import csv
import re
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path

import yt_dlp


ROOT_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = ROOT_DIR / "output" / "yt_results.csv"
OUTPUT_DIR = Path(r"C:\Dev\al_vault_obs\temp")


def sanitize_filename(value: str, max_length: int = 180) -> str:
    value = re.sub(r'[<>:"/\\|?*\x00-\x1F]', " ", value)
    value = re.sub(r"\s+", " ", value).strip().rstrip(".")
    return value[:max_length].rstrip() or "untitled"


def choose_language(subtitles: dict) -> str | None:
    if not subtitles:
        return None

    preferred = ["en", "en-US", "en-GB", "it"]
    for language in preferred:
        if language in subtitles:
            return language

    for language in subtitles:
        if language.startswith(("en", "it")):
            return language

    return next(iter(subtitles))


def parse_vtt(text: str) -> list[str]:
    lines: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line == "WEBVTT" or "-->" in line:
            continue
        line = re.sub(r"<[^>]+>", "", line)
        line = re.sub(r"&amp;", "&", line)
        line = re.sub(r"&lt;", "<", line)
        line = re.sub(r"&gt;", ">", line)
        if line and (not lines or lines[-1] != line):
            lines.append(line)
    return lines


def open_in_chrome(url: str) -> None:
    try:
        chrome = webbrowser.get("chrome")
    except webbrowser.Error as exc:
        raise RuntimeError("Google Chrome could not be located") from exc

    if not chrome.open_new(url):
        raise RuntimeError(f"Could not open URL in Google Chrome: {url}")


def download_transcript(url: str, csv_channel: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory() as temp_dir:
        probe_options = {
            "quiet": True,
            "skip_download": True,
            "extract_flat": False,
        }

        with yt_dlp.YoutubeDL(probe_options) as ydl:
            info = ydl.extract_info(url, download=False)

        video_id = info.get("id") or "unknown"
        title = info.get("title") or "Untitled video"
        channel = info.get("channel") or info.get("uploader") or csv_channel or "Unknown channel"

        manual_subtitles = info.get("subtitles") or {}
        automatic_subtitles = info.get("automatic_captions") or {}

        language = choose_language(manual_subtitles)
        subtitle_source = "manual"
        if language is None:
            language = choose_language(automatic_subtitles)
            subtitle_source = "automatic"

        if language is None:
            return False, f"No transcript or captions available: {title}"

        download_options = {
            "quiet": True,
            "skip_download": True,
            "subtitlesformat": "vtt",
            "subtitleslangs": [language],
            "writesubtitles": subtitle_source == "manual",
            "writeautomaticsub": subtitle_source == "automatic",
            "outtmpl": str(Path(temp_dir) / "%(id)s.%(ext)s"),
        }

        with yt_dlp.YoutubeDL(download_options) as ydl:
            ydl.extract_info(url, download=True)

        subtitle_files = list(Path(temp_dir).glob("*.vtt"))
        if not subtitle_files:
            subtitle_files = list(Path(temp_dir).glob("*.srt"))

        if not subtitle_files:
            return False, f"Could not download the {language} transcript: {title}"

        subtitle_text = subtitle_files[0].read_text(encoding="utf-8", errors="replace")
        if subtitle_files[0].suffix.lower() == ".vtt":
            transcript_lines = parse_vtt(subtitle_text)
        else:
            transcript_lines = parse_vtt(
                subtitle_text.replace("\n\n", "\n").replace(" --> ", " --> ")
            )

        if not transcript_lines:
            return False, f"Transcript is empty: {title}"

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        base_name = sanitize_filename(f"{title} - {channel}")
        output_file = OUTPUT_DIR / f"{base_name}.md"

        if output_file.exists():
            output_file = OUTPUT_DIR / f"{base_name} - {video_id}.md"

        markdown = (
            "---\n"
            f'title: "{title.replace(chr(34), chr(39))}"\n'
            f'channel: "{channel.replace(chr(34), chr(39))}"\n'
            f"source: \"{url}\"\n"
            f"video_id: \"{video_id}\"\n"
            f'language: "{language}"\n'
            f'caption_source: "{subtitle_source}"\n'
            f'downloaded: "{datetime.now().isoformat(timespec="seconds")}"\n'
            "---\n\n"
            f"# {title}\n\n"
            f"**Channel:** {channel}  \n"
            f"**Source:** {url}\n\n"
            "## Transcript\n\n"
            + "\n\n".join(transcript_lines)
            + "\n"
        )

        output_file.write_text(markdown, encoding="utf-8")
        return True, str(output_file)


def main() -> None:
    if not CSV_FILE.exists():
        raise FileNotFoundError(f"CSV file not found: {CSV_FILE}")

    selected_count = 0

    with CSV_FILE.open("r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)

        if not reader.fieldnames or "URL" not in reader.fieldnames or "Export" not in reader.fieldnames:
            raise ValueError("The CSV must contain 'URL' and 'Export' columns")

        for row in reader:
            if (row.get("Export") or "").strip().lower() != "x":
                continue

            url = (row.get("URL") or "").strip()
            if not url:
                continue

            selected_count += 1

            if "/playlist?" in url:
                print(f"SKIPPED playlist: {url}")
                continue

            try:
                open_in_chrome(url)
                success, message = download_transcript(url, (row.get("YT_Channel") or "").strip())
                print(("SAVED: " if success else "FAILED: ") + message)
            except Exception as exc:
                print(f"FAILED: {url} -> {exc}")

    print(f"Processed {selected_count} row(s) marked with 'x'.")


if __name__ == "__main__":
    main()
