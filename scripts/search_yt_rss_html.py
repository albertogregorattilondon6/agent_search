"""Search a YouTube channel for a keyword using direct YouTube HTML and RSS (no yt-dlp, no API key)."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import quote

import requests
# pyrefly: ignore[missing-import]
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
# Consent cookie avoids GDPR consent interstitial redirects when fetching channel HTML.
YOUTUBE_SOCS_COOKIE = "CAESEwgDEgk0ODE3Nzk3MjQaAmVuIAEaBgiA_LyaBg"

ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}


def _create_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})
    session.cookies.set("SOCS", YOUTUBE_SOCS_COOKIE, domain=".youtube.com")
    return session


def _extract_yt_initial_data(html: str) -> dict[str, Any]:
    match = re.search(r"var ytInitialData\s*=\s*(\{.*?\});\s*</script>", html, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return {}


def _extract_channel_id(html: str) -> str | None:
    match = re.search(r'"externalId"\s*:\s*"(UC[A-Za-z0-9_-]+)"', html)
    return match.group(1) if match else None


def _collect_video_renderers(node: Any, out: list[dict[str, str]]) -> None:
    """Recursively extract (videoId, title) pairs from ytInitialData videoRenderer objects."""
    if isinstance(node, dict):
        renderer = node.get("videoRenderer")
        if isinstance(renderer, dict):
            vid_id = renderer.get("videoId")
            runs = (renderer.get("title") or {}).get("runs") or []
            title = "".join(r.get("text", "") for r in runs if isinstance(r, dict)).strip()
            if not title:
                title = str((renderer.get("title") or {}).get("simpleText") or "").strip()
            if vid_id and title:
                out.append(
                    {
                        "url": f"https://www.youtube.com/watch?v={vid_id}",
                        "title": title,
                    }
                )
        for val in node.values():
            _collect_video_renderers(val, out)
    elif isinstance(node, list):
        for item in node:
            _collect_video_renderers(item, out)


def _parse_rss_entries(xml_text: str, keyword: str) -> list[dict[str, str]]:
    """Parse YouTube Atom RSS XML and return keyword-matching entries with publication_date."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    keyword_lower = keyword.lower()
    matches: list[dict[str, str]] = []
    for entry in root.findall("atom:entry", ATOM_NS):
        title = (entry.findtext("atom:title", default="", namespaces=ATOM_NS) or "").strip()
        if keyword_lower not in title.lower():
            continue
        vid_id = (entry.findtext("yt:videoId", default="", namespaces=ATOM_NS) or "").strip()
        link_el = entry.find("atom:link", ATOM_NS)
        url = (
            str(link_el.attrib.get("href", "")).strip()
            if link_el is not None
            else (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
        )
        published = (entry.findtext("atom:published", default="", namespaces=ATOM_NS) or "").strip()
        pub_date = published[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", published) else "Unknown"
        if url:
            matches.append({"url": url, "title": title, "publication_date": pub_date})
    return matches


def _fetch_watch_publication_date(url: str, session: requests.Session) -> str:
    """Fetch a YouTube watch page HTML and extract its YYYY-MM-DD upload date."""
    try:
        resp = session.get(url, timeout=15)
        if resp.status_code != 200:
            return "Unknown"
    except requests.RequestException:
        return "Unknown"

    soup = BeautifulSoup(resp.text, "html.parser")
    date_meta = soup.find("meta", attrs={"itemprop": "uploadDate"}) or soup.find(
        "meta", attrs={"itemprop": "datePublished"}
    )
    if date_meta and date_meta.get("content"):
        m = re.match(r"(\d{4}-\d{2}-\d{2})", str(date_meta["content"]))
        if m:
            return m.group(1)

    m = re.search(r'"(?:uploadDate|publishDate)"\s*:\s*"(\d{4}-\d{2}-\d{2})', resp.text)
    return m.group(1) if m else "Unknown"


def search_youtube_html_rss(
    channel: str,
    keyword: str,
    session: requests.Session | None = None,
) -> list[dict[str, str]]:
    """Search a YouTube channel using direct channel HTML search and Atom RSS.

    Returns a list of dicts with keys: 'url', 'title', and 'publication_date'.
    """
    http = session or _create_session()
    base_url = (
        channel.rstrip("/")
        if channel.startswith("http")
        else f"https://www.youtube.com/{channel.lstrip('/')}"
    )
    search_url = f"{base_url}/search?query={quote(keyword)}"

    resp = http.get(search_url, timeout=15)
    resp.raise_for_status()
    html = resp.text

    results_by_url: dict[str, dict[str, str]] = {}

    # 1. Check recent videos via official YouTube Atom RSS feed (dates included directly).
    channel_id = _extract_channel_id(html)
    if channel_id:
        rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
        try:
            rss_resp = http.get(rss_url, timeout=15)
            if rss_resp.status_code == 200:
                for item in _parse_rss_entries(rss_resp.text, keyword):
                    results_by_url[item["url"]] = item
        except requests.RequestException:
            pass

    # 2. Parse full channel search results from ytInitialData in the HTML.
    initial_data = _extract_yt_initial_data(html)
    renderers: list[dict[str, str]] = []
    _collect_video_renderers(initial_data, renderers)

    keyword_lower = keyword.lower()
    missing_date_items: list[dict[str, str]] = []
    for item in renderers:
        if keyword_lower not in item["title"].lower():
            continue
        if item["url"] not in results_by_url:
            missing_date_items.append(item)
            results_by_url[item["url"]] = {
                "url": item["url"],
                "title": item["title"],
                "publication_date": "Unknown",
            }

    if missing_date_items:
        with ThreadPoolExecutor(max_workers=4) as pool:
            dates = list(
                pool.map(lambda it: _fetch_watch_publication_date(it["url"], http), missing_date_items)
            )
        for item, pub_date in zip(missing_date_items, dates):
            results_by_url[item["url"]]["publication_date"] = pub_date

    results = list(results_by_url.values())
    results.sort(key=lambda item: item["publication_date"], reverse=True)
    return results


if __name__ == "__main__":
    CHANNEL = "@francescociulla"
    KEYWORD = "docker tutorial"

    videos = search_youtube_html_rss(CHANNEL, KEYWORD)
    if not videos:
        print(f"No videos found on {CHANNEL} matching '{KEYWORD}'.")
    else:
        print(f"Found {len(videos)} video(s) on {CHANNEL} matching '{KEYWORD}':\n")
        for idx, video in enumerate(videos, start=1):
            print(f"{idx}. [{video['publication_date']}] {video['title']}")
            print(f"   {video['url']}")

# test