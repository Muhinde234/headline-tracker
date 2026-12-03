# Methodology and design decisions

This page explains how the headline tracker works and why we built it this way.

## 1. Collecting (`src/collect.py`)

- **Sources.** KT Press (`https://www.ktpress.rw/feed/`) and Taarifa
  (`https://taarifa.rw/feed/`). Both offer an RSS feed, so we do not scrape web pages.
- **Being polite.** Before reading a feed we download the site's `robots.txt` and check
  that our User-Agent is allowed. Every request sends the User-Agent
  `AIMS-Rwanda-HeadlineTracker/0.1 (student project, Big Data Analytics with Python)`,
  waits at most 20 seconds, and we pause 2 seconds between sites.
- **Errors.** If one site fails (timeout, 403, no internet), the error is logged and the
  other sites are still collected.

## 2. Cleaning

| Field | Where it comes from | What we do |
|---|---|---|
| headline | `<title>` | strip spaces |
| site | our `FEEDS` list | — |
| published | `<pubDate>`, e.g. `Wed, 02 Dec 2026 19:02:39 +0000` | read with `email.utils.parsedate_to_datetime`, convert to `Africa/Kigali` (UTC+2) |
| section | first `<category>` | skip layout labels such as `big-story` and `latestnews` |
| author | `<dc:creator>` | as given |
| link | `<link>` | used as the unique key |
| summary | `<description>` | remove HTML with BeautifulSoup, drop the "The post … appeared first on" line, keep at most 2 sentences |
| topics | headline + summary | keyword matching, see below |

We never read `<content:encoded>` (the full article). The article belongs to the newspaper.

## 3. Topics

We wrote our own keyword list for 7 topics: agriculture, health, education, economy,
sport, politics and culture. The headline and summary are lower-cased and searched for
each keyword as a **whole word** (so `tea` does not match `team`). An article can have
several topics; an article with none is counted as `other`.

## 4. Storing (`outputs/`)

New articles are added to `outputs/headlines.parquet`; rows with a link we already have
are dropped, so no article is saved twice. We also write `outputs/headlines.csv`.

- **Parquet** keeps data types: `topics` stays a list and `published` stays a date with
  its time zone. It is also compressed.
- **CSV** is plain text and has no list type, so topics are joined as `health;economy`.

## 5. Weekly email (`src/send_email.py`)

Takes the articles of the last 7 days and builds a plain-text report: articles per topic,
the 5 most used words in headlines and summaries (without stop words such as "the" or
"Rwanda"), and the headlines grouped by topic. It is sent through Gmail
(`smtp.gmail.com`, port 465, SSL) with an app password read from `.env`.
`--dry-run` prints the email instead of sending it.

## 6. Scheduling

We use **GitHub Actions** (`.github/workflows/`): collection at 07:00 and 19:00 Kigali
time (`0 5,17 * * *` in UTC) and the email on Monday at 08:00 (`0 6 * * 1`). Each
collection run commits the updated data back to the repository, because every run starts
on a fresh machine. We chose it over cron because no team member's computer has to stay on.

## 7. Known limitations

- Each feed lists only its latest ~10 articles. If a site publishes more than that
  between two runs, the extra articles are missed.
- Keyword tagging matches words, not meaning, so it can tag an article wrongly
  (e.g. a business story that mentions a "pharmacy student" is tagged *education*).
- If a site gives several categories, we keep only the first one as the section.
- The same story on two sites is counted twice (optional extra, not done yet).
- No Kinyarwanda site yet (optional extra).
