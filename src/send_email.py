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
from html import escape
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from collect import KIGALI, PARQUET_PATH

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

ACCENT = "#0B6E99"
# One fixed colour per topic, used by the HTML email and the dashboard.
TOPIC_COLORS = {
    "agriculture": "#2E7D32",
    "health": "#C62828",
    "education": "#6A1B9A",
    "economy": "#0B6E99",
    "sport": "#EF6C00",
    "politics": "#455A64",
    "culture": "#AD1457",
    "other": "#9E9E9E",
}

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


def build_subject(df, start, end):
    """The email subject line, e.g. 'Rwanda headlines: 20 articles, 26 Nov to 03 Dec 2026'."""
    return f"Rwanda headlines: {len(df)} articles, {start:%d %b} to {end:%d %b %Y}"


def html_heading(text):
    """A small section title for the HTML email."""
    return (
        f'<h3 style="font-size:15px;text-transform:uppercase;letter-spacing:.05em;'
        f'color:#5F6B7A;margin:24px 0 10px;">{text}</h3>'
    )


def build_email_html(df, start, end):
    """Build the same report as build_email_body, as HTML with inline styles for email apps."""
    parts = [
        '<div style="font-family:Arial,Helvetica,sans-serif;max-width:680px;margin:auto;color:#1F2933;">',
        f'<div style="background:{ACCENT};color:#ffffff;padding:20px 24px;border-radius:8px 8px 0 0;">',
        '<div style="font-size:20px;font-weight:bold;">Rwanda news headlines: weekly report</div>',
        f'<div style="opacity:.85;margin-top:4px;">{start:%a %d %b %Y} to {end:%a %d %b %Y} (Kigali time)</div>',
        "</div>",
        '<div style="border:1px solid #E3E8EE;border-top:none;padding:8px 24px 20px;border-radius:0 0 8px 8px;">',
        f'<p><b>{len(df)}</b> articles from <b>{df["site"].nunique()}</b> news site(s).</p>',
    ]
    if df.empty:
        parts.append("<p>No articles were collected in this period.</p></div></div>")
        return "".join(parts)

    counts = topic_counts(df)
    parts.append(html_heading("Articles per topic"))
    parts.append('<table style="width:100%;border-collapse:collapse;">')
    for topic, count in counts.items():
        width = round(100 * count / counts.max())
        color = TOPIC_COLORS.get(topic, ACCENT)
        parts.append(
            f'<tr><td style="width:110px;padding:4px 0;">{topic.title()}</td>'
            '<td style="padding:4px 10px;"><div style="background:#F0F3F6;border-radius:4px;">'
            f'<div style="width:{width}%;background:{color};height:12px;border-radius:4px;"></div></div></td>'
            f'<td style="width:36px;text-align:right;font-weight:bold;">{count}</td></tr>'
        )
    parts.append("</table>")

    parts.append(html_heading("Top 5 words"))
    for word, count in top_words(df):
        parts.append(
            '<span style="display:inline-block;background:#E6F1F7;color:#0B6E99;border-radius:999px;'
            f'padding:4px 12px;margin:0 6px 6px 0;">{escape(word)} <b>{count}</b></span>'
        )

    parts.append(html_heading("Headlines by topic"))
    for topic in counts.index:
        color = TOPIC_COLORS.get(topic, ACCENT)
        parts.append(
            f'<div style="border-left:4px solid {color};padding-left:12px;margin:16px 0;">'
            f'<div style="font-weight:bold;color:{color};margin-bottom:6px;">{topic.title()}</div>'
        )
        for row in articles_for_topic(df, topic).itertuples():
            parts.append(
                f'<div style="margin-bottom:10px;"><a href="{escape(row.link)}" '
                f'style="color:#1F2933;font-weight:bold;text-decoration:none;">{escape(row.headline)}</a>'
                f'<div style="color:#5F6B7A;font-size:13px;">{escape(row.site)} · {row.published:%a %d %b, %H:%M}</div></div>'
            )
        parts.append("</div>")
    parts.append("</div></div>")
    return "".join(parts)


def send_email(subject, body, html=None):
    """Send the report through Gmail, with the address and app password from .env.

    body is the plain-text version; html (optional) is shown by email apps that support it.
    """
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
    if html:
        message.add_alternative(html, subtype="html")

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
    subject = build_subject(week, start, end)
    body = build_email_body(week, start, end)

    if args.dry_run:
        print(f"Subject: {subject}\n\n{body}")
    else:
        send_email(subject, body, build_email_html(week, start, end))
        print(f"Email sent: {subject}")


if __name__ == "__main__":
    main()
