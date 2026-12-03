"""Collect headlines from Rwandan news RSS feeds and save them to outputs/.

Run:  python src/collect.py
"""
import logging
import re
import time
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

import feedparser
import pandas as pd
import requests
from bs4 import BeautifulSoup

FEEDS = {
    "KT Press": "https://www.ktpress.rw/feed/",
    "Taarifa": "https://taarifa.rw/feed/",
    "Umuseke": "https://umuseke.rw/feed/",  # in Kinyarwanda
}
HEADERS = {
    "User-Agent": "AIMS-Rwanda-HeadlineTracker/0.1 (student project, Big Data Analytics with Python)"
}
TIMEOUT = 20  # seconds to wait for the site before giving up
PAUSE_SECONDS = 2  # wait between two sites, to be polite
KIGALI = ZoneInfo("Africa/Kigali")

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"
PARQUET_PATH = OUTPUT_DIR / "headlines.parquet"
CSV_PATH = OUTPUT_DIR / "headlines.csv"

# Category tags the site uses for page layout, not real sections.
NOT_SECTIONS = {"big-story", "latestnews", "amakuru aheruka", "uncategorized"}  # amakuru aheruka = latest news
# Sections that hold adverts, not news; these articles are not kept. (izamamaza = adverts)
ADVERT_SECTIONS = {"izamamaza", "advertisement", "sponsored"}

# Two articles from different sites tell the same story if their headlines share at
# least this share of words and they were published within this time of each other.
SAME_STORY_THRESHOLD = 0.3
SAME_STORY_WINDOW = pd.Timedelta(hours=48)

# A sentence ends at . ! or ? followed by a space, but not after titles like "Dr."
SENTENCE_END = re.compile(
    r"(?<!\bDr\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bProf\.)(?<=[.!?])\s+"
)

# Our own keyword list, in English and Kinyarwanda (second line of each topic).
# Keywords are matched as whole words in lower case.
TOPICS = {
    "agriculture": [
        "agriculture", "agricultural", "farmer", "farmers", "farming", "maize",
        "coffee", "tea", "harvest", "crop", "crops", "livestock", "irrigation",
        "fertiliser", "fertilizer", "beans", "potatoes", "food security",
        "ubuhinzi", "abahinzi", "umuhinzi", "ibigori", "ikawa", "icyayi", "umusaruro",
        "ubworozi", "amatungo", "ifumbire", "ibishyimbo",
    ],
    "health": [
        "health", "hospital", "hospitals", "disease", "malaria", "hiv", "vaccine",
        "vaccination", "doctor", "doctors", "nurses", "patients", "hepatitis",
        "cancer", "marburg", "mpox", "rbc", "pharmacy",
        "ubuzima", "ibitaro", "indwara", "malariya", "abaganga", "umuganga",
        "urukingo", "inkingo", "abarwayi", "sida",
    ],
    "education": [
        "education", "school", "schools", "student", "students", "pupils", "exam",
        "exams", "examination", "examinations", "university", "teacher",
        "teachers", "nesa", "scholarship", "graduates",
        "uburezi", "ishuri", "amashuri", "abanyeshuri", "umunyeshuri", "ikizamini",
        "ibizamini", "kaminuza", "abarimu", "mwarimu",
    ],
    "economy": [
        "economy", "economic", "bnr", "inflation", "gdp", "bank", "banks",
        "investment", "investors", "trade", "export", "exports", "budget", "tax",
        "taxes", "revenue", "dividend", "surplus", "loan", "business",
        "finance", "financial", "stock exchange", "fintech", "tourism",
        "rwandair", "airline", "aviation", "flights",
        "ubukungu", "ishoramari", "abashoramari", "imisoro", "umusoro", "banki",
        "ubucuruzi", "imari", "amafaranga", "ubukerarugendo",
    ],
    "sport": [
        "sport", "sports", "football", "amavubi", "apr fc", "rayon sports",
        "basketball", "cycling", "tour du rwanda", "cricket", "volleyball",
        "marathon", "league", "coach", "fifa", "caf",
        "siporo", "umupira", "shampiyona", "amagare", "imikino", "umutoza", "ikipe",
    ],
    "politics": [
        "government", "minister", "ministry", "president", "kagame", "parliament",
        "senate", "cabinet", "election", "elections", "policy", "diplomatic",
        "ambassador", "m23", "drc", "peace", "security", "court", "courts",
        "judge", "judges", "judiciary", "justice", "police",
        "polisi", "guverinoma", "minisitiri", "minisiteri", "perezida", "inteko", "sena",
        "amatora", "politiki", "umutekano", "amahoro", "urukiko", "inkiko", "ubutabera",
    ],
    "culture": [
        "culture", "cultural", "music", "musician", "artist", "artists", "concert",
        "festival", "film", "fashion", "dj", "djs", "entertainment",
        "umuco", "umuziki", "muzika", "umuhanzi", "abahanzi", "igitaramo",
        "iserukiramuco", "filime", "imideli",
    ],
}


def allowed_by_robots(url):
    """Read the site's robots.txt and check that our User-Agent may fetch url."""
    parts = urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    response = requests.get(robots_url, headers=HEADERS, timeout=TIMEOUT)
    if response.status_code == 404:
        return True  # no robots.txt means no rules
    response.raise_for_status()
    parser = RobotFileParser()
    parser.parse(response.text.splitlines())
    return parser.can_fetch(HEADERS["User-Agent"], url)


def fetch_feed(url):
    """Download an RSS feed and return it parsed by feedparser."""
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return feedparser.parse(response.content)


def to_kigali_time(date_text):
    """Turn an RSS date like 'Wed, 02 Dec 2026 19:02:39 +0000' into Kigali time."""
    if not date_text:
        return None
    try:
        published = parsedate_to_datetime(date_text)
    except (TypeError, ValueError):
        return None
    if published.tzinfo is None:  # date had no time zone: assume UTC
        published = published.replace(tzinfo=timezone.utc)
    return published.astimezone(KIGALI)


def get_section(entry):
    """Return the first category that is a real section, or None."""
    for tag in entry.get("tags", []):
        if tag.term.lower() not in NOT_SECTIONS:
            return tag.term
    return None


def make_summary(html, max_sentences=2):
    """Strip the HTML, drop the 'The post ... appeared first on' line, keep 2 sentences."""
    soup = BeautifulSoup(html or "", "html.parser")
    paragraphs = [" ".join(p.get_text().split()) for p in soup.find_all("p")]
    if not paragraphs:  # summary was plain text without <p> tags
        paragraphs = [" ".join(soup.get_text().split())]
    text = " ".join(p for p in paragraphs if not p.startswith("The post "))
    text = text.replace("[…]", "…")  # Taarifa marks a cut summary with [...]
    sentences = SENTENCE_END.split(text)
    return " ".join(sentences[:max_sentences])


def tag_topics(text):
    """Return every topic that has at least one keyword in text."""
    text = text.lower()
    return [
        topic
        for topic, keywords in TOPICS.items()
        if any(re.search(rf"\b{re.escape(word)}\b", text) for word in keywords)
    ]


def headline_words(headline):
    """The set of meaningful words in a headline: longer than 3 letters, not 'rwanda' or 'kigali'."""
    words = re.findall(r"[a-z0-9]+", headline.lower())
    return {word for word in words if len(word) > 3 and word not in {"rwanda", "kigali"}}


def similarity(words_a, words_b):
    """Jaccard similarity: words the two headlines share, divided by all their words."""
    if not words_a or not words_b:
        return 0.0
    return len(words_a & words_b) / len(words_a | words_b)


def find_same_stories(df):
    """For each article, the link of an earlier article from another site that tells
    the same story (similar headline, published within SAME_STORY_WINDOW), or None.
    """
    first_tellings = []  # (published, site, link, words), oldest first
    same_story_as = {}
    for row in df.dropna(subset=["published"]).sort_values("published").itertuples():
        words = headline_words(row.headline)
        match = None
        for published, site, link, other_words in reversed(first_tellings):
            if row.published - published > SAME_STORY_WINDOW:
                break  # the rest are even older
            if site != row.site and similarity(words, other_words) >= SAME_STORY_THRESHOLD:
                match = link
                break
        if match is None:
            first_tellings.append((row.published, row.site, row.link, words))
        same_story_as[row.Index] = match
    return pd.Series(same_story_as, index=df.index, dtype=object)


def clean_entry(entry, site):
    """Keep only the fields we need from one feed entry (never the full article)."""
    headline = entry.get("title", "").strip()
    summary = make_summary(entry.get("summary"))
    return {
        "headline": headline,
        "site": site,
        "published": to_kigali_time(entry.get("published")),
        "section": get_section(entry),
        "author": entry.get("author"),
        "link": entry.get("link"),
        "summary": summary,
        "topics": tag_topics(f"{headline} {summary}"),
    }


def collect_all():
    """Fetch every feed in FEEDS politely; if one site fails, log it and go on."""
    articles = []
    for number, (site, url) in enumerate(FEEDS.items()):
        if number > 0:
            time.sleep(PAUSE_SECONDS)
        try:
            if not allowed_by_robots(url):
                logging.warning("%s: robots.txt does not allow %s, skipped", site, url)
                continue
            feed = fetch_feed(url)
        except requests.RequestException as error:
            logging.error("%s: could not fetch the feed (%s)", site, error)
            continue
        site_articles = [clean_entry(entry, site) for entry in feed.entries]
        logging.info("%s: %d articles in the feed", site, len(site_articles))
        articles.extend(site_articles)
    return articles


def save_articles(articles):
    """Merge new articles with the saved ones, drop duplicate links, write Parquet and CSV.

    Returns (number of new articles, total number of articles).
    """
    new = pd.DataFrame(articles)
    if PARQUET_PATH.exists():
        old = pd.read_parquet(PARQUET_PATH)
        combined = pd.concat([old, new], ignore_index=True)
        old_links = set(old["link"])
    else:
        combined = new
        old_links = set()
    combined = combined.drop_duplicates(subset="link", keep="first")
    is_advert = combined["section"].fillna("").str.lower().isin(ADVERT_SECTIONS)
    combined = combined[~is_advert].copy()
    # Apply the current rules again, so they also fix articles saved before.
    layout_label = combined["section"].fillna("").str.lower().isin(NOT_SECTIONS)
    combined.loc[layout_label, "section"] = None
    combined["topics"] = (combined["headline"] + " " + combined["summary"]).map(tag_topics)
    combined["same_story_as"] = find_same_stories(combined)
    combined = combined.sort_values("published", ascending=False)

    OUTPUT_DIR.mkdir(exist_ok=True)
    combined.to_parquet(PARQUET_PATH, index=False)
    csv_version = combined.assign(topics=combined["topics"].apply(";".join))
    csv_version.to_csv(CSV_PATH, index=False)
    added = (~combined["link"].isin(old_links)).sum()
    return int(added), len(combined)


def main():
    """Collect all feeds and save the result."""
    articles = collect_all()
    if not articles:
        logging.error("No articles collected, nothing saved.")
        return
    added, total = save_articles(articles)
    logging.info("%d new articles saved, %d in total -> %s", added, total, PARQUET_PATH)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
