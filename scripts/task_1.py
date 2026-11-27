"""Task 1: Search configured YouTube channels and websites for topic-relevant resources.

Reads:
    - resources/topic.md
    - resources/info_sources.md

Writes:
    - output/search_results.xlsx
"""

from __future__ import annotations

import heapq
import io
import logging
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin, urlparse, urlunparse

import openpyxl
import requests
import yt_dlp
from bs4 import BeautifulSoup
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pypdf import PdfReader

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_TOPIC_PATH = BASE_DIR / "resources" / "topic.md"
DEFAULT_SOURCES_PATH = BASE_DIR / "resources" / "info_sources.md"
DEFAULT_OUTPUT_PATH = BASE_DIR / "output" / "search_results.xlsx"

OUTPUT_COLUMNS = [
    "source_url",
    "result_url",
    "title",
    "published_year",
    "note",
    "my_selection",
    "processed",
]

STOPWORDS = {
    "about",
    "all",
    "and",
    "anti",
    "are",
    "con",
    "dal",
    "dalla",
    "degli",
    "dei",
    "del",
    "dell",
    "della",
    "delle",
    "dello",
    "for",
    "from",
    "gli",
    "how",
    "il",
    "in",
    "into",
    "la",
    "le",
    "lo",
    "negli",
    "nei",
    "nel",
    "nella",
    "nelle",
    "nello",
    "of",
    "on",
    "or",
    "per",
    "sul",
    "sulla",
    "the",
    "to",
    "tra",
    "una",
    "uno",
    "what",
    "with",
}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


@dataclass(frozen=True)
class TopicConfig:
    """Parsed topic phrases and extracted weighted search terms."""

    phrases: list[str]
    atomic_compounds: list[str]
    keywords: list[str]
    search_queries: list[str]


@dataclass(frozen=True)
class SourceSpec:
    """Single source line parsed from resources/info_sources.md."""

    raw_source: str
    source_url: str
    source_type: str  # "youtube" or "website"
    year_from: int
    max_results: int


@dataclass
class SearchResult:
    """Candidate or selected resource entry for Excel output."""

    source_url: str
    result_url: str
    title: str
    published_year: int | str
    note: str
    score: float = 0.0
    my_selection: str = ""
    processed: str = ""
    matched_terms: list[str] = field(default_factory=list)


def normalize_text(text: str) -> str:
    """Lowercase, strip accents, and collapse non-alphanumeric whitespace."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^\w\s]+", " ", ascii_text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def parse_topic_file(topic_path: Path = DEFAULT_TOPIC_PATH) -> TopicConfig:
    """Parse resources/topic.md into phrases, compound tokens, keywords, and queries."""
    raw = topic_path.read_text(encoding="utf-8")
    phrases: list[str] = []
    for line in raw.splitlines():
        for part in line.split(","):
            phrase = part.strip()
            if phrase and phrase not in phrases:
                phrases.append(phrase)

    if not phrases:
        raise ValueError(f"No topic phrases found in {topic_path}")

    atomic_compounds: list[str] = []
    keywords: list[str] = []
    consumed_single_heads: set[str] = set()

    for phrase in phrases:
        tokens = normalize_text(phrase).split()
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            # Bind "<word> <1-char>" pairs (e.g. "vitamin d", "vitamina d", "omega 3")
            # as atomic compounds so bare "vitamina" doesn't match "vitamina A".
            if i + 1 < len(tokens) and len(tokens[i + 1]) == 1:
                compound = f"{tok} {tokens[i + 1]}"
                if compound not in atomic_compounds:
                    atomic_compounds.append(compound)
                consumed_single_heads.add(tok)
                i += 2
                continue
            i += 1

    for phrase in phrases:
        for tok in normalize_text(phrase).split():
            if len(tok) < 3 or tok in STOPWORDS or tok in consumed_single_heads:
                continue
            if tok not in keywords:
                keywords.append(tok)

    search_queries = _build_compact_queries(phrases, atomic_compounds, keywords)
    return TopicConfig(
        phrases=phrases,
        atomic_compounds=atomic_compounds,
        keywords=keywords,
        search_queries=search_queries,
    )


def _build_compact_queries(
    phrases: list[str],
    atomic_compounds: list[str],
    keywords: list[str],
) -> list[str]:
    """Generate concise search queries suitable for YouTube and site search boxes."""
    queries: list[str] = []
    seen_norm: set[str] = set()

    def add_query(q: str) -> None:
        norm = normalize_text(q)
        if norm and norm not in seen_norm:
            seen_norm.add(norm)
            queries.append(q.strip())

    for compound in atomic_compounds:
        # Pair each atomic compound with its local-language context keywords from phrases.
        for phrase in phrases:
            norm_phrase = normalize_text(phrase)
            if compound in norm_phrase:
                context_words = [
                    w
                    for w in norm_phrase.split()
                    if len(w) >= 4 and w not in STOPWORDS and w not in compound.split()
                ]
                if context_words:
                    add_query(f"{compound} {context_words[0]}")
        add_query(compound)

    if not queries:
        for phrase in phrases:
            add_query(phrase)

    if not queries and keywords:
        add_query(" ".join(keywords[:3]))

    return queries[:6]


def parse_info_sources_file(sources_path: Path = DEFAULT_SOURCES_PATH) -> list[SourceSpec]:
    """Parse resources/info_sources.md into structured SourceSpec entries."""
    sources: list[SourceSpec] = []
    for line_no, raw_line in enumerate(
        sources_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 3:
            raise ValueError(
                f"Invalid format at {sources_path}:{line_no}: expected 'source, year_from, max_results'"
            )
        raw_source, year_str, count_str = parts
        year_from = int(year_str)
        max_results = int(count_str)

        if raw_source.startswith("@") or "youtube.com" in raw_source.lower() or "youtu.be" in raw_source.lower():
            source_type = "youtube"
            if raw_source.startswith("@"):
                source_url = f"https://www.youtube.com/{raw_source}"
            else:
                source_url = raw_source.rstrip("/")
        else:
            source_type = "website"
            source_url = raw_source if raw_source.startswith(("http://", "https://")) else f"https://{raw_source}"

        sources.append(
            SourceSpec(
                raw_source=raw_source,
                source_url=source_url,
                source_type=source_type,
                year_from=year_from,
                max_results=max_results,
            )
        )
    return sources


def _token_boundary_pattern(term: str) -> re.Pattern[str]:
    escaped = re.escape(term).replace(r"\ ", r"\s+")
    return re.compile(rf"(?<!\w){escaped}(?!\w)")


def _keyword_matches(norm_text: str, keyword: str) -> bool:
    if _token_boundary_pattern(keyword).search(norm_text):
        return True
    # Allow Italian/English inflectional variants for longer stems (e.g. tumore/tumori/tumorale).
    if len(keyword) >= 6:
        stem = keyword[:-1]
        if re.search(rf"(?<!\w){re.escape(stem)}\w*", norm_text):
            return True
    return False


def score_content(
    topic: TopicConfig,
    title: str,
    body: str,
    url: str = "",
) -> tuple[float, str, list[str]]:
    """Score relevance of title/body/url against TopicConfig and explain selection."""
    norm_title = normalize_text(title)
    norm_body = normalize_text(body)
    norm_url = normalize_text(url)

    score = 0.0
    title_hits: list[str] = []
    body_hits: list[str] = []
    matched_compounds = 0
    matched_keywords = 0

    for phrase in topic.phrases:
        norm_phrase = normalize_text(phrase)
        if not norm_phrase:
            continue
        pat = _token_boundary_pattern(norm_phrase)
        if pat.search(norm_title):
            score += 10.0
            if phrase not in title_hits:
                title_hits.append(phrase)
        elif pat.search(norm_body):
            score += 6.0
            if phrase not in body_hits:
                body_hits.append(phrase)

    for compound in topic.atomic_compounds:
        pat = _token_boundary_pattern(compound)
        in_title = bool(pat.search(norm_title) or pat.search(norm_url))
        in_body = bool(pat.search(norm_body))
        if in_title:
            score += 6.0
            matched_compounds += 1
            if compound not in title_hits:
                title_hits.append(compound)
        elif in_body:
            score += 4.0
            matched_compounds += 1
            if compound not in body_hits:
                body_hits.append(compound)

    for kw in topic.keywords:
        in_title = _keyword_matches(norm_title, kw) or _keyword_matches(norm_url, kw)
        in_body = _keyword_matches(norm_body, kw)
        if in_title:
            score += 2.5
            matched_keywords += 1
            if kw not in title_hits:
                title_hits.append(kw)
        elif in_body:
            score += 1.5
            matched_keywords += 1
            if kw not in body_hits:
                body_hits.append(kw)

    # Require substantive topic alignment: if atomic compounds exist (e.g. "vitamin d"),
    # require at least one compound match so unrelated "vitamina A" items are filtered out.
    if topic.atomic_compounds and matched_compounds == 0:
        return 0.0, "", []
    if not topic.atomic_compounds and matched_keywords < 2 and score < 6.0:
        return 0.0, "", []

    # Small bonus when both the primary subject and context keywords appear together.
    if matched_compounds > 0 and matched_keywords > 0:
        score += 2.0

    note_parts: list[str] = []
    if title_hits:
        note_parts.append(f"Title/URL match: {', '.join(title_hits[:5])}")
    if body_hits:
        note_parts.append(f"Description/Content match: {', '.join(body_hits[:5])}")
    all_matched = list(dict.fromkeys(title_hits + body_hits))
    return score, "; ".join(note_parts), all_matched


def _extract_flat_youtube_entries(url: str, max_items: int = 35) -> list[dict]:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "extract_flat": True,
        "playlistend": max_items,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        logger.warning("yt-dlp flat extraction failed for %s: %s", url, exc)
        return []

    if not info:
        return []
    return [entry for entry in (info.get("entries") or []) if entry]


def _fetch_youtube_video_details(video_url: str) -> dict | None:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "skip_download": True,
        "extract_flat": False,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(video_url, download=False)
    except Exception as exc:
        logger.debug("Failed to fetch video metadata for %s: %s", video_url, exc)
        return None


def _parse_yt_year(info: dict) -> int | None:
    upload_date = info.get("upload_date")
    if isinstance(upload_date, str) and len(upload_date) >= 4 and upload_date[:4].isdigit():
        return int(upload_date[:4])
    for ts_key in ("release_timestamp", "timestamp"):
        ts = info.get(ts_key)
        if isinstance(ts, (int, float)) and ts > 0:
            from datetime import datetime, timezone

            return datetime.fromtimestamp(ts, tz=timezone.utc).year
    return None


def search_youtube_channel(source: SourceSpec, topic: TopicConfig) -> list[SearchResult]:
    """Search a YouTube channel without an API key using yt-dlp."""
    logger.info("Searching YouTube channel: %s (from %d, top %d)", source.source_url, source.year_from, source.max_results)

    candidate_map: dict[str, dict] = {}
    search_urls = [
        f"{source.source_url}/search?query={requests.utils.quote(q)}"
        for q in topic.search_queries[:4]
    ]
    # Also scan recent uploads in case channel search misses recent titles.
    search_urls.append(f"{source.source_url}/videos")

    for feed_url in search_urls:
        entries = _extract_flat_youtube_entries(feed_url, max_items=25)
        for entry in entries:
            vid_id = entry.get("id")
            vid_url = entry.get("url") or (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
            if not vid_url or "watch?v=" not in vid_url:
                continue
            if vid_url not in candidate_map:
                candidate_map[vid_url] = entry

    if not candidate_map:
        logger.warning("No candidate videos discovered for %s", source.source_url)
        return []

    # Prioritize candidates whose title already aligns with the topic, keeping total metadata fetches bounded.
    def pre_rank(item: tuple[str, dict]) -> tuple[float, int]:
        _, entry = item
        title = entry.get("title") or ""
        s, _, _ = score_content(topic, title, "", "")
        return (s, 1 if entry.get("title") else 0)

    ordered_urls = [
        url
        for url, _ in sorted(candidate_map.items(), key=pre_rank, reverse=True)[: max(source.max_results * 6, 25)]
    ]

    detailed: list[dict] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(_fetch_youtube_video_details, url): url for url in ordered_urls}
        for fut in as_completed(futures):
            info = fut.result()
            if info:
                detailed.append(info)

    results: list[SearchResult] = []
    for info in detailed:
        pub_year = _parse_yt_year(info)
        if pub_year is None or pub_year < source.year_from:
            continue

        title = (info.get("title") or "").strip()
        description = (info.get("description") or "").strip()
        video_url = info.get("webpage_url") or f"https://www.youtube.com/watch?v={info.get('id')}"

        score, note, matched_terms = score_content(topic, title, description, video_url)
        if score <= 0:
            continue

        results.append(
            SearchResult(
                source_url=source.source_url,
                result_url=video_url,
                title=title,
                published_year=pub_year,
                note=f"{note} (YouTube {pub_year})",
                score=score,
                matched_terms=matched_terms,
            )
        )

    results.sort(key=lambda r: (r.score, int(r.published_year)), reverse=True)
    selected = results[: source.max_results]
    logger.info("Selected %d/%d matching videos for %s", len(selected), len(results), source.source_url)
    return selected


def extract_published_year(url: str, html_or_soup: BeautifulSoup | None = None, text: str = "") -> int | None:
    """Extract publication year from URL, HTML meta/JSON-LD tags, or visible text."""
    # 1. URL date patterns like /2025-11-29/ or /2024/03/
    url_match = re.search(r"/(20\d{2}|19\d{2})(?:[-/]\d{2}(?:[-/]\d{2})?)?(?:/|$)", url)
    if url_match:
        return int(url_match.group(1))

    if html_or_soup is not None:
        meta_selectors = [
            ("meta", {"property": "article:published_time"}, "content"),
            ("meta", {"property": "og:updated_time"}, "content"),
            ("meta", {"name": "date"}, "content"),
            ("meta", {"name": "pubdate"}, "content"),
            ("meta", {"name": "DC.date.issued"}, "content"),
            ("time", {}, "datetime"),
        ]
        for tag, attrs, attr_name in meta_selectors:
            found = html_or_soup.find(tag, attrs=attrs)
            if found and found.get(attr_name):
                ym = re.search(r"(20\d{2}|19\d{2})", str(found.get(attr_name)))
                if ym:
                    return int(ym.group(1))

        for script in html_or_soup.find_all("script", attrs={"type": "application/ld+json"}):
            raw_json = script.string or ""
            ym = re.search(r'"datePublished"\s*:\s*"?(20\d{2}|19\d{2})', raw_json)
            if ym:
                return int(ym.group(1))

    # 3. Visible publication strings like "Pubblicato il 15/11/2026" or "2024-05-10"
    if text:
        pub_match = re.search(
            r"(?:pubblicato\s+il|published(?:\s+on)?|data)\s*:?\s*(?:\d{1,2}[/-]\d{1,2}[/-](20\d{2}|19\d{2})|(20\d{2}|19\d{2})[-/]\d{1,2}[-/]\d{1,2})",
            text[:2500],
            re.IGNORECASE,
        )
        if pub_match:
            yr = pub_match.group(1) or pub_match.group(2)
            if yr:
                return int(yr)

    return None


def _clean_html_for_scoring(soup: BeautifulSoup) -> tuple[str, str]:
    """Return (title, main_body_text) with navigation/footer boilerplate removed."""
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    cloned = BeautifulSoup(str(soup), "html.parser")
    for tag in cloned(["script", "style", "noscript", "nav", "header", "footer", "aside"]):
        tag.decompose()
    main = cloned.find("main") or cloned.find("article") or cloned.body or cloned
    text = main.get_text(" ", strip=True)
    return title, text


def _canonicalize_url(url: str) -> str:
    parsed = urlparse(url)
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, parsed.query, ""))


def _is_same_site(candidate_url: str, base_host: str) -> bool:
    parsed = urlparse(candidate_url)
    if parsed.scheme not in ("http", "https"):
        return False
    cand_host = parsed.netloc.lower().removeprefix("www.")
    target_host = base_host.lower().removeprefix("www.")
    return cand_host == target_host


def _should_skip_url(url: str) -> bool:
    lower = url.lower()
    if any(
        bad in lower
        for bad in (
            "cookieslaw",
            "login",
            "register",
            "wp-login",
            "mailto:",
            "javascript:",
            "#",
        )
    ):
        return True
    path = urlparse(lower).path
    skip_exts = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".mp3", ".mp4", ".zip", ".css", ".js", ".ico")
    return path.endswith(skip_exts)


def _extract_pdf_text_and_year(resp: requests.Response, url: str) -> tuple[str, str, int | None]:
    if len(resp.content) > 12 * 1024 * 1024:
        return "", "", None
    try:
        reader = PdfReader(io.BytesIO(resp.content))
    except Exception:
        return "", "", None

    meta_title = ""
    year: int | None = extract_published_year(url)
    if reader.metadata:
        meta_title = str(reader.metadata.get("/Title") or "").strip()
        if year is None:
            cdate = str(reader.metadata.get("/CreationDate") or reader.metadata.get("/ModDate") or "")
            ym = re.search(r"(20\d{2}|19\d{2})", cdate)
            if ym:
                year = int(ym.group(1))

    pages_text = []
    for page in reader.pages[:15]:
        try:
            pages_text.append(page.extract_text() or "")
        except Exception:
            continue
    full_text = "\n".join(pages_text)
    if year is None:
        year = extract_published_year(url, text=full_text)
    title = meta_title or Path(urlparse(url).path).name
    return title, full_text, year


def search_website(source: SourceSpec, topic: TopicConfig, max_pages: int = 160) -> list[SearchResult]:
    """Search and crawl a website (and linked PDFs) without external search APIs."""
    logger.info("Searching website: %s (from %d, top %d)", source.source_url, source.year_from, source.max_results)

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    parsed_base = urlparse(source.source_url)
    base_host = parsed_base.netloc
    base_origin = f"{parsed_base.scheme}://{parsed_base.netloc}"

    visited: set[str] = set()
    queue: list[tuple[int, int, str]] = []
    queued_set: set[str] = set()
    seq_counter = 0

    def enqueue(link: str, tier: int = 2) -> None:
        nonlocal seq_counter
        canon = _canonicalize_url(link)
        if canon in visited or canon in queued_set:
            return
        if not _is_same_site(canon, base_host) or _should_skip_url(canon):
            return
        queued_set.add(canon)
        heapq.heappush(queue, (tier, seq_counter, canon))
        seq_counter += 1

    enqueue(source.source_url, tier=0)

    # Probe sitemap.xml gently (ignore 404/500).
    for sitemap_path in ("/sitemap.xml", "/sitemap_index.xml"):
        try:
            sm_resp = session.get(base_origin + sitemap_path, timeout=10)
            if sm_resp.status_code == 200 and "<loc>" in sm_resp.text:
                for loc in re.findall(r"<loc>\s*(https?://[^<\s]+)\s*</loc>", sm_resp.text):
                    loc_norm = normalize_text(loc)
                    tier = 0 if any(c in loc_norm for c in topic.atomic_compounds) else 2
                    enqueue(loc, tier=tier)
        except Exception:
            pass

    # Fetch landing page first to discover internal search forms.
    try:
        home_resp = session.get(source.source_url, timeout=15)
        if home_resp.status_code == 200 and "text/html" in home_resp.headers.get("Content-Type", ""):
            home_soup = BeautifulSoup(home_resp.text, "html.parser")
            for form in home_soup.find_all("form"):
                action = urljoin(home_resp.url, form.get("action") or "")
                input_names = [
                    inp.get("name")
                    for inp in form.find_all("input")
                    if inp.get("name") and inp.get("type", "text").lower() in ("text", "search", "")
                ]
                if input_names and _is_same_site(action, base_host):
                    q_param = input_names[0]
                    for query in topic.search_queries[:4]:
                        sep = "&" if "?" in action else "?"
                        enqueue(f"{action}{sep}{q_param}={requests.utils.quote(query)}", tier=0)
    except Exception as exc:
        logger.warning("Failed to fetch landing page %s: %s", source.source_url, exc)

    results_by_url: dict[str, SearchResult] = {}
    pages_fetched = 0

    while queue and pages_fetched < max_pages:
        _, _, url = heapq.heappop(queue)
        if url in visited:
            continue
        visited.add(url)

        try:
            resp = session.get(url, timeout=15)
        except Exception as exc:
            logger.debug("Request failed for %s: %s", url, exc)
            continue

        pages_fetched += 1
        if resp.status_code != 200:
            continue

        final_url = _canonicalize_url(resp.url)
        visited.add(final_url)
        ctype = resp.headers.get("Content-Type", "").lower()

        if final_url.lower().endswith(".pdf") or "application/pdf" in ctype:
            title, body_text, pub_year = _extract_pdf_text_and_year(resp, final_url)
            if pub_year is not None and pub_year < source.year_from:
                continue
            score, note, matched_terms = score_content(topic, title, body_text, final_url)
            if score > 0:
                year_val: int | str = pub_year if pub_year is not None else "Undated"
                year_note = f"PDF {pub_year}" if pub_year is not None else "PDF, date not specified"
                results_by_url[final_url] = SearchResult(
                    source_url=source.source_url,
                    result_url=final_url,
                    title=title,
                    published_year=year_val,
                    note=f"{note} ({year_note})",
                    score=score + (0.5 if pub_year is not None else 0.0),
                    matched_terms=matched_terms,
                )
            continue

        if "text/html" not in ctype and "application/xhtml" not in ctype:
            continue

        soup = BeautifulSoup(resp.text, "html.parser")
        is_search_page = "ricerca" in final_url.lower() or "?q=" in final_url.lower() or "?s=" in final_url.lower()
        is_listing_page = bool(re.search(r"/notizie(?:/\d+)?\.html$", final_url.lower()))

        # Inspect links in the main content first for listing/search pages to avoid sidebar noise.
        link_root = soup
        if is_listing_page or is_search_page:
            cleaned_for_links = BeautifulSoup(str(soup), "html.parser")
            for tag in cleaned_for_links(["nav", "header", "footer", "aside"]):
                tag.decompose()
            link_root = cleaned_for_links.find("main") or cleaned_for_links.body or cleaned_for_links

        page_article_years: list[int] = []
        pagination_links: list[str] = []
        for anchor in link_root.find_all("a", href=True):
            href = urljoin(final_url, anchor["href"])
            canon_href = _canonicalize_url(href)
            if not _is_same_site(canon_href, base_host) or _should_skip_url(canon_href):
                continue

            ym = re.search(r"/(20\d{2}|19\d{2})-\d{2}-\d{2}/", canon_href)
            if ym:
                yr = int(ym.group(1))
                page_article_years.append(yr)
                if yr < source.year_from:
                    continue

            if re.search(r"/notizie/\d+\.html$", canon_href.lower()):
                pagination_links.append(canon_href)
                continue

            anchor_norm = normalize_text(anchor.get_text(" ", strip=True) + " " + canon_href)
            has_topic_signal = any(c in anchor_norm for c in topic.atomic_compounds) or any(
                kw in anchor_norm for kw in topic.keywords
            )
            is_section_hub = any(
                seg in canon_href.lower()
                for seg in ("principi-attivi", "traduzione", "notizie.html", "archivio-newsletter", "domande-frequenti", "capire-il-cancro")
            )

            if is_search_page or has_topic_signal or canon_href.lower().endswith(".pdf"):
                link_tier = 0
            elif is_section_hub:
                link_tier = 1
            else:
                link_tier = 2
            enqueue(canon_href, tier=link_tier)

        if not is_listing_page or not page_article_years or max(page_article_years) >= source.year_from:
            for p_link in pagination_links:
                enqueue(p_link, tier=1)

        # Skip indexing search-result / pagination aggregator pages themselves as final documents.
        if is_search_page or is_listing_page:
            continue

        title, body_text = _clean_html_for_scoring(soup)
        pub_year = extract_published_year(final_url, soup, body_text)
        if pub_year is not None and pub_year < source.year_from:
            continue

        score, note, matched_terms = score_content(topic, title, body_text, final_url)
        if score > 0:
            year_val = pub_year if pub_year is not None else "Undated"
            year_note = f"Web {pub_year}" if pub_year is not None else "Web, date not specified"
            results_by_url[final_url] = SearchResult(
                source_url=source.source_url,
                result_url=final_url,
                title=title or final_url,
                published_year=year_val,
                note=f"{note} ({year_note})",
                score=score + (0.5 if pub_year is not None else 0.0),
                matched_terms=matched_terms,
            )

    ranked = sorted(
        results_by_url.values(),
        key=lambda r: (r.score, int(r.published_year) if isinstance(r.published_year, int) else 0),
        reverse=True,
    )
    selected = ranked[: source.max_results]
    logger.info(
        "Crawled %d pages; selected %d/%d matching pages for %s",
        pages_fetched,
        len(selected),
        len(ranked),
        source.source_url,
    )
    return selected


def load_existing_workbook_flags(output_path: Path) -> dict[str, tuple[str, str]]:
    """Preserve existing my_selection and processed flags keyed by result_url."""
    if not output_path.exists():
        return {}
    wb = openpyxl.load_workbook(output_path, read_only=True)
    ws = wb.active
    headers = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1), [])]
    if "result_url" not in headers:
        wb.close()
        return {}

    idx_url = headers.index("result_url")
    idx_sel = headers.index("my_selection") if "my_selection" in headers else None
    idx_proc = headers.index("processed") if "processed" in headers else None

    flags: dict[str, tuple[str, str]] = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        url_val = row[idx_url] if idx_url < len(row) else None
        if not url_val:
            continue
        sel_val = str(row[idx_sel] or "") if idx_sel is not None and idx_sel < len(row) else ""
        proc_val = str(row[idx_proc] or "") if idx_proc is not None and idx_proc < len(row) else ""
        if sel_val or proc_val:
            flags[str(url_val)] = (sel_val, proc_val)
    wb.close()
    return flags


def write_results_to_excel(
    results: Iterable[SearchResult],
    output_path: Path = DEFAULT_OUTPUT_PATH,
) -> Path:
    """Write SearchResult rows to output/search_results.xlsx with formatting."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    existing_flags = load_existing_workbook_flags(output_path)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "search_results"

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    ws.append(OUTPUT_COLUMNS)
    for col_idx in range(1, len(OUTPUT_COLUMNS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    deduped: list[SearchResult] = []
    seen_urls: set[str] = set()
    for res in results:
        if res.result_url in seen_urls:
            continue
        seen_urls.add(res.result_url)
        if res.result_url in existing_flags:
            sel_val, proc_val = existing_flags[res.result_url]
            res.my_selection = res.my_selection or sel_val
            res.processed = res.processed or proc_val
        deduped.append(res)

    link_font = Font(color="0563C1", underline="single")
    for row_idx, res in enumerate(deduped, start=2):
        ws.append(
            [
                res.source_url,
                res.result_url,
                res.title,
                res.published_year,
                res.note,
                res.my_selection,
                res.processed,
            ]
        )
        for url_col in (1, 2):
            c = ws.cell(row=row_idx, column=url_col)
            if isinstance(c.value, str) and c.value.startswith(("http://", "https://")):
                c.hyperlink = c.value
                c.font = link_font
        ws.cell(row=row_idx, column=3).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(row=row_idx, column=4).alignment = Alignment(horizontal="center", vertical="top")
        ws.cell(row=row_idx, column=5).alignment = Alignment(wrap_text=True, vertical="top")

    col_widths = {1: 38, 2: 52, 3: 48, 4: 15, 5: 55, 6: 14, 7: 14}
    for col_idx, width in col_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(OUTPUT_COLUMNS))}{max(len(deduped) + 1, 1)}"

    wb.save(output_path)
    logger.info("Saved %d rows to %s", len(deduped), output_path)
    return output_path


def run_task_1(
    topic_path: Path = DEFAULT_TOPIC_PATH,
    sources_path: Path = DEFAULT_SOURCES_PATH,
    output_path: Path = DEFAULT_OUTPUT_PATH,
) -> list[SearchResult]:
    """Execute Task 1 end-to-end and export results to Excel."""
    topic = parse_topic_file(topic_path)
    sources = parse_info_sources_file(sources_path)
    logger.info("Loaded %d topic phrases and %d sources", len(topic.phrases), len(sources))

    all_results: list[SearchResult] = []
    for source in sources:
        if source.source_type == "youtube":
            all_results.extend(search_youtube_channel(source, topic))
        else:
            all_results.extend(search_website(source, topic))

    write_results_to_excel(all_results, output_path)
    return all_results


if __name__ == "__main__":
    run_task_1()
