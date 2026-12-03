"""Build the weekly Rwanda headlines report and send it with Gmail.

Run:  python src/send_email.py --dry-run   (print the email only)
      python src/send_email.py             (really send it)
"""
import argparse
import os
import re
import smtplib
from collections import Counter
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from collect import KIGALI, PARQUET_PATH

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

# Common English words that say nothing about the topic of the news.
STOP_WORDS = {
    "the", "and", "for", "are", "was", "were", "has", "have", "had", "his", "her",
    "its", "their", "they", "them", "this", "that", "these", "those", "with",
    "from", "into", "over", "after", "before", "about", "under", "between",
    "will", "would", "could", "should", "can", "may", "not", "but", "also",
    "who", "what", "when", "where", "which", "while", "how", "than", "then",
    "been", "being", "more", "most", "some", "such", "all", "any", "out", "our",
    "you", "your", "she", "him", "one", "two", "new", "said", "says", "say",
    "year", "years", "during", "through", "against", "other", "very", "just",
}
# Words that appear in almost every article on Rwandan sites, so they tell us nothing.
NEWS_STOP_WORDS = {
    "rwanda", "rwandan", "rwandans", "kigali", "country", "national",
    "rwf", "billion", "million", "percent",
}


def load_articles(start, end):
    """Read the saved headlines and keep those published between start and end."""
    if not PARQUET_PATH.exists():
        raise SystemExit(f"{PARQUET_PATH} not found. Run collect.py first.")
    df = pd.read_parquet(PARQUET_PATH)
    in_period = (df["published"] >= start) & (df["published"] <= end)
    return df[in_period].sort_values("published", ascending=False)


def topic_counts(df):
    """Count articles per topic; articles without a topic count as 'other'."""
    topics = df["topics"].apply(lambda t: list(t) if len(t) else ["other"])
    return topics.explode().value_counts()


def top_words(df, n=5):
    """Return the n most used words in headlines and summaries, without stop words."""
    text = " ".join(df["headline"].fillna("") + " " + df["summary"].fillna("")).lower()
    words = re.findall(r"[a-z]+", text)
    counts = Counter(
        word for word in words
        if len(word) > 2 and word not in STOP_WORDS and word not in NEWS_STOP_WORDS
    )
    return counts.most_common(n)


def articles_for_topic(df, topic):
    """Return the articles tagged with topic ('other' means no topic at all)."""
    if topic == "other":
        return df[df["topics"].apply(len) == 0]
    return df[df["topics"].apply(lambda t: topic in list(t))]


def build_email_body(df, start, end):
    """Build the plain-text report: articles per topic, top 5 words, headlines by topic."""
    lines = [
        "Rwanda news headlines tracker - weekly report",
        f"Period: {start:%a %d %b %Y} to {end:%a %d %b %Y} (Kigali time)",
        f"{len(df)} articles from {df['site'].nunique()} news site(s)",
        "",
    ]
    if df.empty:
        lines.append("No articles were collected in this period.")
        return "\n".join(lines)

    counts = topic_counts(df)
    lines.append("ARTICLES PER TOPIC")
    lines += [f"  {topic:<14}{count:>4}" for topic, count in counts.items()]

    lines += ["", "TOP 5 WORDS"]
    for rank, (word, count) in enumerate(top_words(df), start=1):
        lines.append(f"  {rank}. {word} ({count})")

    lines += ["", "HEADLINES BY TOPIC"]
    for topic in counts.index:
        lines += ["", f"== {topic.upper()} =="]
        for row in articles_for_topic(df, topic).itertuples():
            lines.append(f"- {row.headline} ({row.site}, {row.published:%a %d %b %H:%M})")
            lines.append(f"  {row.link}")
    return "\n".join(lines)


def send_email(subject, body):
    """Send the report through Gmail, with the address and app password from .env."""
    load_dotenv(ENV_PATH)
    sender = os.getenv("GMAIL_ADDRESS")
    password = os.getenv("GMAIL_APP_PASSWORD")
    recipient = os.getenv("REPORT_RECIPIENT") or sender
    if not sender or not password:
        raise SystemExit("Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD in the .env file.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender, password)
        server.send_message(message)


def main():
    """Build the report for the last 7 days and send it (or print it with --dry-run)."""
    parser = argparse.ArgumentParser(description="Send the weekly Rwanda headlines report.")
    parser.add_argument("--dry-run", action="store_true", help="print the email instead of sending it")
    args = parser.parse_args()

    end = datetime.now(KIGALI)
    start = end - timedelta(days=7)
    week = load_articles(start, end)
    subject = f"Rwanda headlines: {len(week)} articles, {start:%d %b} to {end:%d %b %Y}"
    body = build_email_body(week, start, end)

    if args.dry_run:
        print(f"Subject: {subject}\n\n{body}")
    else:
        send_email(subject, body)
        print(f"Email sent: {subject}")


if __name__ == "__main__":
    main()
