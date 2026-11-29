"""Unit tests for scripts/search_yt_google.py."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from scripts.search_yt_google import (
    _normalize_watch_url,
    load_dotenv,
    search_youtube_with_google,
)


def test_normalize_watch_url() -> None:
    assert (
        _normalize_watch_url("https://www.youtube.com/watch?v=i9M2YBSKp4M&t=12s")
        == "https://www.youtube.com/watch?v=i9M2YBSKp4M"
    )
    assert (
        _normalize_watch_url("https://youtu.be/i9M2YBSKp4M?si=xyz")
        == "https://www.youtube.com/watch?v=i9M2YBSKp4M"
    )
    assert _normalize_watch_url("https://www.youtube.com/@francescociulla") is None


def test_load_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TEST_GOOGLE_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text('TEST_GOOGLE_KEY="abc123"\n# comment\n', encoding="utf-8")
    load_dotenv(env_file)
    assert "abc123" == __import__("os").environ["TEST_GOOGLE_KEY"]


def test_missing_credentials_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_CSE_ID", raising=False)
    with pytest.raises(RuntimeError, match="Missing Google Search credentials"):
        search_youtube_with_google("@francescociulla", "docker tutorial")


def test_search_youtube_with_google_filters_and_parses() -> None:
    cse_response = MagicMock()
    cse_response.status_code = 200
    cse_response.json.return_value = {
        "items": [
            {"link": "https://www.youtube.com/watch?v=i9M2YBSKp4M"},
            {"link": "https://www.youtube.com/watch?v=otherchan123"},
        ]
    }

    match_html = """
    <html>
      <head>
        <meta property="og:title" content="Docker Tutorial Crash Course"/>
      </head>
      <body>
        <meta itemprop="uploadDate" content="2023-11-16T06:33:37-08:00"/>
        <span itemprop="author">
          <link href="http://www.youtube.com/@francescociulla" itemprop="url"/>
        </span>
      </body>
    </html>
    """
    other_html = """
    <html>
      <head><meta property="og:title" content="Docker Tutorial by Someone Else"/></head>
      <body>
        <meta itemprop="uploadDate" content="2024-01-10T00:00:00Z"/>
        <span itemprop="author">
          <link href="http://www.youtube.com/@someoneelse" itemprop="url"/>
        </span>
      </body>
    </html>
    """

    watch_match_resp = MagicMock(status_code=200, text=match_html)
    watch_other_resp = MagicMock(status_code=200, text=other_html)

    session = MagicMock()
    session.headers = {}
    session.get.side_effect = [cse_response, watch_match_resp, watch_other_resp]

    results = search_youtube_with_google(
        channel="@francescociulla",
        keyword="docker tutorial",
        api_key="dummy-key",
        cse_id="dummy-cse",
        session=session,
    )

    assert results == [
        {
            "url": "https://www.youtube.com/watch?v=i9M2YBSKp4M",
            "title": "Docker Tutorial Crash Course",
            "publication_date": "2023-11-16",
        }
    ]
