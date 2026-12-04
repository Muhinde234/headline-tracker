# Rwanda news headlines tracker

Collects headlines from Rwandan news sites twice a day, tags each one with topics,
saves them without duplicates, and sends a weekly email that says what was in the news.

Group project for *Big Data Analytics with Python*, AIMS Rwanda.
The project follows the [World Bank project template](https://github.com/worldbank/template).

## The problem

A policy research institute in Kigali needs to know, week by week, which topics dominate
Rwanda's news, such as agriculture, health or education. Today an intern reads the news
sites by hand once a week and writes a summary note. This is slow, depends on one person,
misses articles, and can't be checked or compared over time. This project does that work
automatically.

## What it does

- Reads the RSS feeds of **KT Press** and **Taarifa** (English) and **Umuseke**
  (Kinyarwanda), with no scraping. It checks `robots.txt`, sends a User-Agent that says
  who we are, and pauses between sites. Adverts are skipped.
- For each article it keeps: headline, site, publication time in **Kigali time**,
  section, author, link, a summary of at most two sentences (from the feed itself),
  and the topics it matches from our own keyword list (in English and Kinyarwanda).
  The full article text is never stored.
- Spots the **same story told by two sites** (even in two languages) and counts it once.
- Saves everything to `outputs/headlines.parquet` (and `outputs/headlines.csv`),
  using the link as a unique key so no article is saved twice.
- Once a week, emails the number of articles per topic, the five most used words,
  and the headlines grouped by topic.
- A dashboard (`src/app.py`) shows the same data as charts and tables.

How the code works, step by step: [docs/how-it-works.md](docs/how-it-works.md).
More detail on every decision: [docs/methodology.md](docs/methodology.md).

## Project structure

```
.github/workflows/      collect.yml (twice a day), weekly_email.yml (Monday), tests.yml (every push)
.streamlit/config.toml  dashboard theme
data/                   placeholder for raw input data (empty: we read live RSS feeds)
docs/                   methodology.md, Jupyter Book settings (_config.yml, _toc.yml)
notebooks/              placeholder for exploration notebooks
outputs/                headlines.parquet, headlines.csv (made by collect.py)
src/
  collect.py            fetch feeds, clean, tag topics, save
  send_email.py         build and send the weekly report
  app.py                Streamlit dashboard
tests/                  automated tests (run with: pytest)
.env.example            the settings you need to fill in (copy to .env)
requirements.txt        Python packages
pyproject.toml          project information
CITATION.cff, LICENSE   how to cite, licence (MIT)
```

## How to run it

Needs Python 3.11 or newer (tested with Python 3.14 on Windows).

```bash
# 1. Get the code
git clone https://github.com/Muhinde234/headline-tracker.git
cd headline-tracker

# 2. Create a virtual environment and install the packages
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt

# 3. Collect headlines (run it as often as you like: no duplicates are saved)
python src/collect.py

# 4. Preview the weekly email without sending it
python src/send_email.py --dry-run
```

Expected output of step 3:

```
2026-12-03 15:13:10 INFO KT Press: 10 articles in the feed
2026-12-03 15:13:23 INFO Taarifa: 10 articles in the feed
2026-12-03 15:13:24 INFO 20 new articles saved, 20 in total -> .../outputs/headlines.parquet
```

To really send the email, copy `.env.example` to `.env` and fill in:

| Variable | What to put |
|---|---|
| `GMAIL_ADDRESS` | the Gmail address that sends the report |
| `GMAIL_APP_PASSWORD` | a Gmail **app password** (Google Account > Security > 2-Step Verification > App passwords), not your normal password |
| `REPORT_RECIPIENT` | who receives the report (leave empty to send it to yourself) |

Then run `python src/send_email.py`. The `.env` file is in `.gitignore` and must never be committed.

## Scheduling

**Option 1: GitHub Actions (what we use).** The two workflows in `.github/workflows/`
run on GitHub's servers. GitHub's cron uses **UTC**, and Kigali is UTC+2, so:

| Job | Kigali time | cron (UTC) |
|---|---|---|
| Collect | 07:00 and 19:00 every day | `0 5,17 * * *` |
| Email | Monday 08:00 | `0 6 * * 1` |

After each collection the workflow commits `outputs/headlines.parquet` back to the repo,
because every run starts on a fresh machine and would otherwise forget the old data.

To set it up on a fork or copy of this repo:

1. *Settings > Actions > General > Workflow permissions*: choose **Read and write permissions**.
2. *Settings > Secrets and variables > Actions*: add `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`
   and `REPORT_RECIPIENT`.
3. *Actions* tab: open a workflow and click **Run workflow** to test it.

**Option 2: cron on a Linux or macOS computer** that stays switched on
(`crontab -e`, replace the path with your own; times are the computer's local time):

```
0 7,19 * * * cd /path/to/headline-tracker && .venv/bin/python src/collect.py >> collect.log 2>&1
0 8 * * 1    cd /path/to/headline-tracker && .venv/bin/python src/send_email.py >> email.log 2>&1
```

On Windows, Task Scheduler does the same job.

## Run the dashboard

```bash
streamlit run src/app.py
```

It opens in your browser at http://localhost:8501. Run the command from the project
folder so the theme in `.streamlit/config.toml` is used. The dashboard only reads
`outputs/headlines.parquet`, so run `collect.py` at least once first.

## Run the tests

```bash
pytest
```

12 tests check the date conversion, summary cleaning, topic tagging (English and
Kinyarwanda), same-story detection and word counts. They also run on GitHub after every push.

## Data and ethics

We store only the headline, a summary of at most two sentences (taken from the feed)
and the link. The full articles stay on the news sites; they belong to the newspapers.
We use the sites' RSS feeds, respect `robots.txt`, identify ourselves in the
User-Agent and pause between requests.

## Team

<!-- Fill in every member's name and what they did. -->

| Name | Contribution |
|---|---|
| Pole MULEYA | Presents the problem statement, the solution and the Collect phase |
| UFITINEMA Fidelia | Presents the Store phase |
| ISHIMWE Yvette | Presents the Clean phase |
| RANDRIAMAMONJY Tokiniaina | Presents the Analyze phase |
| IGIRIMPUHWE Dositha | Presents the Share results and Decide phases and the conclusion |
