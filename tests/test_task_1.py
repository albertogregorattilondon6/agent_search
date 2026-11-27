"""Unit tests for scripts/task_1.py."""

from pathlib import Path

import openpyxl
from bs4 import BeautifulSoup

from scripts.task_1 import (
    OUTPUT_COLUMNS,
    SearchResult,
    extract_published_year,
    parse_info_sources_file,
    parse_topic_file,
    score_content,
    write_results_to_excel,
)


def test_parse_topic_file_binds_vitamin_d(tmp_path: Path) -> None:
    topic_file = tmp_path / "topic.md"
    topic_file.write_text(
        "vitamin D in cancer prevention,\n"
        "vitamina D nella prevenzione anti tumore,\n"
        "vitamina D nella prevenzione anti cancro\n",
        encoding="utf-8",
    )
    topic = parse_topic_file(topic_file)
    assert len(topic.phrases) == 3
    assert "vitamin d" in topic.atomic_compounds
    assert "vitamina d" in topic.atomic_compounds
    assert "vitamin" not in topic.keywords
    assert "vitamina" not in topic.keywords
    assert "cancer" in topic.keywords
    assert "cancro" in topic.keywords
    assert "tumore" in topic.keywords


def test_score_content_rejects_unrelated_vitamin_a(tmp_path: Path) -> None:
    topic_file = tmp_path / "topic.md"
    topic_file.write_text(
        "vitamin D in cancer prevention,\nvitamina D nella prevenzione anti cancro\n",
        encoding="utf-8",
    )
    topic = parse_topic_file(topic_file)

    score_a, _, _ = score_content(
        topic,
        "Vitamina A e prevenzione del cancro",
        "Approfondimento sulla vitamina A e retinoidi contro i tumori.",
    )
    assert score_a == 0.0

    score_d, note_d, _ = score_content(
        topic,
        "Vitamina D nella prevenzione dei tumori",
        "Ruolo del colecalciferolo (vitamina D) nella prevenzione anti cancro.",
    )
    assert score_d > 0.0
    assert "vitamina d" in note_d.lower()


def test_parse_info_sources_file(tmp_path: Path) -> None:
    sources_file = tmp_path / "info_sources.md"
    sources_file.write_text(
        "@bepperocca, 2020, 5\nhttp://www.metododibella.org/it/, 2020, 10\n",
        encoding="utf-8",
    )
    sources = parse_info_sources_file(sources_file)
    assert len(sources) == 2
    assert sources[0].source_type == "youtube"
    assert sources[0].source_url == "https://www.youtube.com/@bepperocca"
    assert sources[0].year_from == 2020
    assert sources[0].max_results == 5
    assert sources[1].source_type == "website"
    assert sources[1].source_url == "http://www.metododibella.org/it/"
    assert sources[1].max_results == 10


def test_extract_published_year() -> None:
    assert (
        extract_published_year(
            "http://www.metododibella.org/it/notizie/2025-11-29/article.html"
        )
        == 2025
    )
    soup = BeautifulSoup(
        '<html><head><meta property="article:published_time" content="2023-04-12T10:00:00Z"/></head></html>',
        "html.parser",
    )
    assert extract_published_year("https://example.com/post", soup, "") == 2023
    assert extract_published_year("https://example.com/page", None, "Pubblicato il 15/11/2026: testo") == 2026
    assert extract_published_year("https://example.com/static", None, "No date here") is None


def test_write_results_to_excel_and_preserve_flags(tmp_path: Path) -> None:
    out_xlsx = tmp_path / "output" / "search_results.xlsx"
    first_batch = [
        SearchResult(
            source_url="https://www.youtube.com/@Drberg",
            result_url="https://www.youtube.com/watch?v=abc123",
            title="Vitamin D and Cancer",
            published_year=2024,
            note="Title/URL match: vitamin d, cancer",
            score=12.0,
        )
    ]
    write_results_to_excel(first_batch, out_xlsx)

    # Simulate user filling my_selection='Y' manually.
    wb = openpyxl.load_workbook(out_xlsx)
    ws = wb.active
    assert [c.value for c in ws[1]] == OUTPUT_COLUMNS
    ws.cell(row=2, column=6, value="Y")
    wb.save(out_xlsx)
    wb.close()

    # Re-run with same URL + a duplicate; verify 'Y' is preserved and duplicate is removed.
    second_batch = [
        SearchResult(
            source_url="https://www.youtube.com/@Drberg",
            result_url="https://www.youtube.com/watch?v=abc123",
            title="Vitamin D and Cancer",
            published_year=2024,
            note="Title/URL match: vitamin d, cancer",
            score=12.0,
        ),
        SearchResult(
            source_url="https://www.youtube.com/@Drberg",
            result_url="https://www.youtube.com/watch?v=abc123",
            title="Duplicate",
            published_year=2024,
            note="Dup",
            score=1.0,
        ),
    ]
    write_results_to_excel(second_batch, out_xlsx)

    wb2 = openpyxl.load_workbook(out_xlsx)
    ws2 = wb2.active
    assert ws2.max_row == 2
    assert ws2.cell(row=2, column=3).value == "Vitamin D and Cancer"
    assert ws2.cell(row=2, column=4).value == 2024
    assert ws2.cell(row=2, column=6).value == "Y"
    wb2.close()

# test

