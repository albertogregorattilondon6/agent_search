"""Unit tests for scripts/search_yt_rss_html.py."""

import json
from unittest.mock import MagicMock

from scripts.search_yt_rss_html import (
    _collect_video_renderers,
    _parse_rss_entries,
    search_youtube_html_rss,
)


def test_parse_rss_entries_filters_keyword() -> None:
    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <yt:videoId>vid11111111</yt:videoId>
        <title>Docker Tutorial for Beginners</title>
        <link rel="alternate" href="https://www.youtube.com/watch?v=vid11111111"/>
        <published>2026-01-15T12:00:00+00:00</published>
      </entry>
      <entry>
        <yt:videoId>vid22222222</yt:videoId>
        <title>Rust Crash Course</title>
        <link rel="alternate" href="https://www.youtube.com/watch?v=vid22222222"/>
        <published>2026-01-16T12:00:00+00:00</published>
      </entry>
    </feed>
    """
    items = _parse_rss_entries(rss_xml, "docker tutorial")
    assert items == [
        {
            "url": "https://www.youtube.com/watch?v=vid11111111",
            "title": "Docker Tutorial for Beginners",
            "publication_date": "2026-01-15",
        }
    ]


def test_collect_video_renderers() -> None:
    payload = {
        "contents": [
            {
                "videoRenderer": {
                    "videoId": "i9M2YBSKp4M",
                    "title": {"runs": [{"text": "Docker Tutorial Crash Course"}]},
                }
            }
        ]
    }
    found: list[dict[str, str]] = []
    _collect_video_renderers(payload, found)
    assert found == [
        {
            "url": "https://www.youtube.com/watch?v=i9M2YBSKp4M",
            "title": "Docker Tutorial Crash Course",
        }
    ]


def test_search_youtube_html_rss_merges_rss_and_html() -> None:
    initial_data = {
        "contents": [
            {
                "videoRenderer": {
                    "videoId": "i9M2YBSKp4M",
                    "title": {"runs": [{"text": "Docker Tutorial Crash Course"}]},
                }
            },
            {
                "videoRenderer": {
                    "videoId": "other123456",
                    "title": {"runs": [{"text": "Unrelated Kubernetes Video"}]},
                }
            },
        ]
    }
    search_html = (
        '<html><script>var ytInitialData = '
        + json.dumps(initial_data)
        + ';</script><span>"externalId":"UCBRxDSTfr2aJVODDh4WG_7g"</span></html>'
    )
    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <yt:videoId>recent99999</yt:videoId>
        <title>New Docker Tutorial 2026</title>
        <link rel="alternate" href="https://www.youtube.com/watch?v=recent99999"/>
        <published>2026-03-01T10:00:00+00:00</published>
      </entry>
    </feed>
    """
    watch_html = '<html><meta itemprop="uploadDate" content="2023-11-16T06:33:37-08:00"/></html>'

    session = MagicMock()
    session.get.side_effect = [
        MagicMock(status_code=200, text=search_html),
        MagicMock(status_code=200, text=rss_xml),
        MagicMock(status_code=200, text=watch_html),
    ]

    results = search_youtube_html_rss("@francescociulla", "docker tutorial", session=session)
    assert results == [
        {
            "url": "https://www.youtube.com/watch?v=recent99999",
            "title": "New Docker Tutorial 2026",
            "publication_date": "2026-03-01",
        },
        {
            "url": "https://www.youtube.com/watch?v=i9M2YBSKp4M",
            "title": "Docker Tutorial Crash Course",
            "publication_date": "2023-11-16",
        },
    ]
