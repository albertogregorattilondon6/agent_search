"""Search a YouTube channel for a keyword using Google Custom Search JSON API.

Requires:
    - GOOGLE_API_KEY: Google API key with Custom Search API enabled
    - GOOGLE_CSE_ID:  Programmable Search Engine ID (cx)

You can set these as environment variables or in a `.env` file at the project root.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup

GOOGLE_SEARCH_ENDPOINT = "https://www.googleapis.com/customsearch/v1"
DEFAULT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def load_dotenv(env_path: Path = DEFAULT_ENV_PATH) -> None:
    """Load simple KEY=VALUE pairs from .env into os.environ if not already set."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _normalize_watch_url(url: str) -> str | None:
    """Return canonical https://www.youtube.com/watch?v=<id> URL if valid."""
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "youtube.com" in host and parsed.path == "/watch":
        vid = parse_qs(parsed.query).get("v", [None])[0]
        if vid:
            return f"https://www.youtube.com/watch?v={vid}"
    if "youtu.be" in host and parsed.path.strip("/"):
        vid = parsed.path.strip("/").split("/")[0]
        return f"https://www.youtube.com/watch?v={vid}"
    return None


def _extract_watch_metadata(
    watch_url: str,
    session: requests.Session,
) -> dict[str, str] | None:
    """Fetch a YouTube watch page without yt-dlp and extract author, title, and date."""
    try:
        resp = session.get(watch_url, timeout=15)
        if resp.status_code != 200:
            return None
    except requests.RequestException:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = str(og_title["content"]).strip()
    elif soup.title and soup.title.string:
        title = soup.title.string.removesuffix(" - YouTube").strip()
    else:
        title = ""

    pub_date = "Unknown"
    date_meta = soup.find("meta", attrs={"itemprop": "uploadDate"}) or soup.find(
        "meta", attrs={"itemprop": "datePublished"}
    )
    if date_meta and date_meta.get("content"):
        m = re.match(r"(\d{4}-\d{2}-\d{2})", str(date_meta["content"]))
        if m:
            pub_date = m.group(1)
    if pub_date == "Unknown":
        m = re.search(r'"(?:uploadDate|publishDate)"\s*:\s*"(\d{4}-\d{2}-\d{2})', resp.text)
        if m:
            pub_date = m.group(1)

    author_url = ""
    author_span = soup.find("span", attrs={"itemprop": "author"})
    if author_span:
        url_link = author_span.find("link", attrs={"itemprop": "url"})
        if url_link and url_link.get("href"):
            author_url = str(url_link["href"]).strip()

    return {
        "url": watch_url,
        "title": title,
        "publication_date": pub_date,
        "author_url": author_url,
    }


def search_youtube_with_google(
    channel: str,
    keyword: str,
    max_results: int = 10,
    api_key: str | None = None,
    cse_id: str | None = None,
    session: requests.Session | None = None,
) -> list[dict[str, str]]:
    """Search a YouTube channel via Google Custom Search API.

    Returns a list of dicts with keys: 'url', 'title', and 'publication_date'.
    """
    load_dotenv()
    resolved_key = api_key or os.environ.get("GOOGLE_API_KEY", "").strip()
    resolved_cse = cse_id or os.environ.get("GOOGLE_CSE_ID", "").strip()
    if not resolved_key or not resolved_cse:
        raise RuntimeError(
            "Missing Google Search credentials. Set GOOGLE_API_KEY and GOOGLE_CSE_ID "
            "in environment variables or in .env."
        )

    handle = channel.strip()
    if handle.startswith("http"):
        handle = "@" + handle.rstrip("/").split("@")[-1]
    elif not handle.startswith("@"):
        handle = f"@{handle}"

    query = f'site:youtube.com/watch "{handle}" "{keyword}"'
    http = session or requests.Session()
    http.headers.update({"User-Agent": USER_AGENT})

    candidate_urls: list[str] = []
    start = 1
    while len(candidate_urls) < max_results and start <= 21:
        page_size = min(10, max_results - len(candidate_urls))
        resp = http.get(
            GOOGLE_SEARCH_ENDPOINT,
            params={
                "key": resolved_key,
                "cx": resolved_cse,
                "q": query,
                "num": page_size,
                "start": start,
            },
            timeout=15,
        )
        resp.raise_for_status()
        items = resp.json().get("items") or []
        if not items:
            break
        for item in items:
            watch_url = _normalize_watch_url(item.get("link", ""))
            if watch_url and watch_url not in candidate_urls:
                candidate_urls.append(watch_url)
        if len(items) < page_size:
            break
        start += 10

    results: list[dict[str, str]] = []
    keyword_lower = keyword.lower()
    handle_lower = handle.lower()

    for url in candidate_urls:
        meta = _extract_watch_metadata(url, http)
        if not meta:
            continue
        author_url = meta["author_url"].lower()
        if author_url and handle_lower not in author_url:
            continue
        if keyword_lower not in meta["title"].lower():
            continue
        results.append(
            {
                "url": meta["url"],
                "title": meta["title"],
                "publication_date": meta["publication_date"],
            }
        )

    results.sort(key=lambda item: item["publication_date"], reverse=True)
    return results


if __name__ == "__main__":
    CHANNEL = "@francescociulla"
    KEYWORD = "docker tutorial"

    try:
        videos = search_youtube_with_google(CHANNEL, KEYWORD)
    except RuntimeError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)

    if not videos:
        print(f"No videos found on {CHANNEL} matching '{KEYWORD}'.")
    else:
        print(f"Found {len(videos)} video(s) on {CHANNEL} matching '{KEYWORD}':\n")
        for idx, video in enumerate(videos, start=1):
            print(f"{idx}. [{video['publication_date']}] {video['title']}")
            print(f"   {video['url']}")
