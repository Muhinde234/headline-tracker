"""Collect headlines from Rwandan news RSS feeds.

Step 1: download the KT Press feed and print the raw fields of a few entries.
"""
import requests
import feedparser

FEED_URL = "https://www.ktpress.rw/feed/"
HEADERS = {
    "User-Agent": "AIMS-Rwanda-HeadlineTracker/0.1 (student project, Big Data Analytics with Python)"
}
TIMEOUT = 20  # seconds to wait for the site before giving up


def fetch_feed(url):
    """Download an RSS feed and return it parsed by feedparser."""
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return feedparser.parse(response.content)


def print_raw_entries(feed, n=3):
    """Print the raw fields we care about for the first n entries."""
    for entry in feed.entries[:n]:
        print("title:    ", entry.get("title"))
        print("link:     ", entry.get("link"))
        print("author:   ", entry.get("author"))
        print("published:", entry.get("published"))
        print("tags:     ", [tag.term for tag in entry.get("tags", [])])
        print("summary:  ", entry.get("summary", "")[:300])
        print("-" * 60)


if __name__ == "__main__":
    feed = fetch_feed(FEED_URL)
    print(f"Feed: {feed.feed.get('title')} | entries: {len(feed.entries)}")
    print("=" * 60)
    print_raw_entries(feed)
