"""Search a YouTube channel for a keyword and return matching videos."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import quote

import yt_dlp


def _fetch_video_metadata(video_url: str) -> dict | None:
    """Fetch full metadata (including upload_date) for a single YouTube video."""
    opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "skip_download": True,
        "extract_flat": False,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(video_url, download=False)


def _format_upload_date(info: dict) -> str:
    """Format upload_date (YYYYMMDD) or timestamp into YYYY-MM-DD."""
    upload_date = info.get("upload_date")
    if isinstance(upload_date, str) and len(upload_date) == 8 and upload_date.isdigit():
        return datetime.strptime(upload_date, "%Y%m%d").strftime("%Y-%m-%d")

    ts = info.get("release_timestamp") or info.get("timestamp")
    if isinstance(ts, (int, float)) and ts > 0:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")

    return "Unknown"


def search_youtube_channel(
    channel: str,
    keyword: str,
    max_results: int = 20,
) -> list[dict[str, str]]:
    """Search a YouTube channel for videos matching keyword.

    Returns a list of dicts with keys: 'url', 'title', and 'publication_date'.
    """
    handle = channel if channel.startswith("http") else f"https://www.youtube.com/{channel.lstrip('/')}"
    search_url = f"{handle.rstrip('/')}/search?query={quote(keyword)}"

    flat_opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "extract_flat": True,
        "playlistend": max_results,
    }
    with yt_dlp.YoutubeDL(flat_opts) as ydl:
        search_info = ydl.extract_info(search_url, download=False) or {}

    candidate_urls: list[str] = []
    keyword_lower = keyword.lower()
    for entry in search_info.get("entries") or []:
        if not entry:
            continue
        vid_id = entry.get("id")
        vid_url = entry.get("url") or (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
        title = entry.get("title") or ""
        if not vid_url or "watch?v=" not in vid_url:
            continue
        if keyword_lower in title.lower() and vid_url not in candidate_urls:
            candidate_urls.append(vid_url)

    if not candidate_urls:
        return []

    with ThreadPoolExecutor(max_workers=4) as pool:
        details = list(pool.map(_fetch_video_metadata, candidate_urls))

    results: list[dict[str, str]] = []
    for info in details:
        if not info:
            continue
        results.append(
            {
                "url": info.get("webpage_url") or f"https://www.youtube.com/watch?v={info.get('id')}",
                "title": info.get("title") or "",
                "publication_date": _format_upload_date(info),
            }
        )

    results.sort(key=lambda item: item["publication_date"], reverse=True)
    return results


if __name__ == "__main__":
    CHANNEL = "@francescociulla"
    KEYWORD = "docker tutorial"

    videos = search_youtube_channel(CHANNEL, KEYWORD)
    if not videos:
        print(f"No videos found on {CHANNEL} matching '{KEYWORD}'.")
    else:
        print(f"Found {len(videos)} video(s) on {CHANNEL} matching '{KEYWORD}':\n")
        for idx, video in enumerate(videos, start=1):
            print(f"{idx}. [{video['publication_date']}] {video['title']}")
            print(f"   {video['url']}")
