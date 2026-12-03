"""Tests for the cleaning, tagging and counting functions.

Run:  pytest
"""
from types import SimpleNamespace

import pandas as pd

from collect import KIGALI, find_same_stories, get_section, make_summary, tag_topics, to_kigali_time
from send_email import top_words, topic_counts, unique_stories


def test_rss_date_becomes_kigali_time():
    published = to_kigali_time("Wed, 02 Dec 2026 19:02:39 +0000")
    assert published.hour == 21  # UTC + 2
    assert published.utcoffset().total_seconds() == 2 * 3600


def test_bad_or_missing_date_gives_none():
    assert to_kigali_time("not a date") is None
    assert to_kigali_time(None) is None


def test_summary_drops_html_and_credit_line_and_keeps_two_sentences():
    html = (
        "<p>First sentence here. Second one too. Third is dropped.</p>"
        '<p>The post <a href="x">Title</a> appeared first on <a href="y">KT PRESS</a>.</p>'
    )
    assert make_summary(html) == "First sentence here. Second one too."


def test_summary_does_not_cut_after_dr():
    html = "<p>When Dr. Salma won, she smiled. Then she left. Bye.</p>"
    assert make_summary(html) == "When Dr. Salma won, she smiled. Then she left."


def test_section_skips_layout_tags():
    entry = {"tags": [SimpleNamespace(term="big-story"), SimpleNamespace(term="Economy")]}
    assert get_section(entry) == "Economy"
    assert get_section({}) is None


def test_topics_match_whole_words_only():
    assert tag_topics("Tea farmers expect a good harvest") == ["agriculture"]
    assert tag_topics("The team won on Sunday") == []  # 'tea' must not match 'team'


def test_article_can_have_several_topics():
    assert tag_topics("Minister opens new hospital") == ["health", "politics"]


def test_kinyarwanda_keywords():
    assert tag_topics("Abahinzi b'ibigori bagiye kubona ifumbire") == ["agriculture"]


def make_articles(rows):
    """Build a small table of articles from (site, published, headline, link) tuples."""
    df = pd.DataFrame(rows, columns=["site", "published", "headline", "link"])
    df["published"] = pd.to_datetime(df["published"]).dt.tz_localize(KIGALI)
    return df


def test_same_story_on_two_sites_is_found():
    df = make_articles([
        ("KT Press", "2026-12-02 19:35", "Egypt's Salma Tammam crowned Africa's Business Heroes 2026 champion", "a"),
        ("Umuseke", "2026-12-03 12:18", "Kigali: Salma Tammam ni we wegukanye irushanwa rya Africa's Business Heroes 2026", "b"),
        ("Taarifa", "2026-12-03 14:04", "Airtel Money Joins FTSE 100 After London Listing", "c"),
    ])
    assert list(find_same_stories(df)) == [None, "a", None]


def test_same_site_or_too_late_is_not_the_same_story():
    df = make_articles([
        ("KT Press", "2026-12-01 10:00", "Salma Tammam crowned Business Heroes champion", "a"),
        ("KT Press", "2026-12-01 12:00", "Salma Tammam crowned Business Heroes champion", "b"),
        ("Taarifa", "2026-12-05 12:00", "Salma Tammam crowned Business Heroes champion", "c"),
    ])
    assert list(find_same_stories(df)) == [None, None, None]


def test_story_told_twice_is_counted_once():
    df = pd.DataFrame({
        "link": ["a", "b", "c"],
        "same_story_as": [None, "a", None],
        "topics": [["economy"], ["economy"], []],
    })
    stories = unique_stories(df)
    assert list(stories["link"]) == ["a", "c"]
    assert topic_counts(stories).to_dict() == {"economy": 1, "other": 1}


def test_top_words_ignore_stop_words():
    df = pd.DataFrame({"headline": ["The coffee and the coffee farmers kandi Rwanda"], "summary": [""]})
    assert top_words(df, n=2) == [("coffee", 2), ("farmers", 1)]
