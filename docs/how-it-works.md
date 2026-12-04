# How the code works: a walkthrough for the team

This page explains the logic of the project, file by file, in the order the data flows.
Read it with the code open next to it. Every function named here exists in `src/`.

## 1. The big picture

```
 News sites (RSS feeds)          GitHub Actions, 07:00 and 19:00 Kigali
 KT Press, Taarifa, Umuseke  ─────────────────────────────────────────┐
                                                                      ▼
                                                            src/collect.py
                                    download → clean → tag topics → find same stories
                                                                      │
                                                                      ▼
                                          outputs/headlines.parquet  (+ headlines.csv)
                                                     │                        │
                        GitHub Actions, Monday 08:00 │                        │ anyone, any time
                                                     ▼                        ▼
                                           src/send_email.py            src/app.py
                                           weekly email (Gmail)         dashboard (Streamlit)
```

Three scripts, one data file in the middle:

| File | Job | Who runs it |
|---|---|---|
| `src/collect.py` | Fetch the feeds, clean every article, save it | GitHub Actions, twice a day |
| `src/send_email.py` | Build the weekly report and email it | GitHub Actions, every Monday |
| `src/app.py` | Show the saved data as charts and tables | Streamlit (locally or on Streamlit Cloud) |

`send_email.py` and `app.py` **never contact the news sites**. They only read the
Parquet file. Only `collect.py` talks to the internet.

### The six phases of the data lifecycle

| Phase | Where in the code | Tools |
|---|---|---|
| 1. Collect | `collect_all()`, `fetch_feed()`, `allowed_by_robots()` (section 2.1); `collect.yml` | `requests`, `feedparser`, `urllib.robotparser`, GitHub Actions |
| 2. Store | `save_articles()` (section 2.3), data file (section 3) | `pandas`, Parquet (`pyarrow`), CSV, Git |
| 3. Clean | `clean_entry()`, `make_summary()`, `to_kigali_time()` (section 2.2), `drop_duplicates` (2.3) | `BeautifulSoup`, `re`, `email.utils`, `zoneinfo`, `pandas` |
| 4. Analyze | `tag_topics()` (2.2), `find_same_stories()` (2.4), `topic_counts()`, `top_words()` (section 4) | `re`, Jaccard similarity, `pandas`, `collections.Counter` |
| 5. Share results | `send_email.py` (section 4), `app.py` (section 5) | `smtplib` + Gmail, `streamlit`, `plotly` |
| 6. Decide | the institute reads the email and the dashboard | dashboard filters and key findings |

In the code, each article is cleaned as it arrives (`clean_entry()`), **before** it is
stored, so raw messy data is never kept. A second clean-up (duplicates, adverts) runs
when saving. The dashboard's slides (Slides button in the sidebar) present the project phase by phase.

## 2. `collect.py`: from feed to table

`main()` calls two functions: `collect_all()`, then `save_articles()`.

### 2.1 Fetching politely: `collect_all()`

For each site in the `FEEDS` dictionary (name → feed URL):

1. **Pause** 2 seconds between sites (`time.sleep(PAUSE_SECONDS)`), so we never hit
   servers quickly one after another.
2. **`allowed_by_robots(url)`**: download the site's `robots.txt` and ask Python's
   `RobotFileParser` whether our User-Agent may read the feed. If not, skip the site.
3. **`fetch_feed(url)`**: download with `requests.get`, sending our **User-Agent**
   (who we are) and a **timeout** (give up after 20 s). `raise_for_status()` turns an
   HTTP error (404, 403, 500) into a Python error. `feedparser.parse` turns the XML
   into Python objects.
4. **If anything fails**, the `try/except requests.RequestException` block logs the
   error and moves on to the next site. One broken site never stops the others.
5. Each entry goes through **`clean_entry(entry, site)`**, which returns one dictionary
   with exactly the fields we keep.

### 2.2 Cleaning one article: `clean_entry()`

This is the only place that decides what we store. Anything not listed here is
thrown away. In particular, the full article (`content:encoded`) is never read.

| Field | Function | Logic |
|---|---|---|
| `headline` | — | the `<title>`, with spaces trimmed |
| `site` | — | the name from `FEEDS` |
| `published` | `to_kigali_time()` | `parsedate_to_datetime` reads `"Wed, 02 Dec 2026 19:02:39 +0000"` (the RSS date format). A date without a time zone is treated as UTC. `.astimezone(KIGALI)` converts to UTC+2. A bad date gives `None` instead of a crash. |
| `section` | `get_section()` | the first `<category>` that is not a layout label (`NOT_SECTIONS`, e.g. `big-story`, `Uncategorized`) |
| `author` | — | `<dc:creator>`, or `None` |
| `link` | — | the article URL, used as the **unique key** |
| `summary` | `make_summary()` | see below |
| `topics` | `tag_topics()` | see below |

**`make_summary(html)`**
1. BeautifulSoup reads the HTML of `<description>` and keeps only the text of each `<p>`.
2. The paragraph starting with `"The post "` (the "appeared first on KT PRESS" credit
   line) is dropped. Taarifa's `[…]` becomes `…`.
3. The `SENTENCE_END` regular expression splits the text into sentences: after `.` `!`
   or `?` followed by a space, **except** after `Dr.`, `Mr.`, `Mrs.`, `Ms.`, `Prof.`
   (so "Dr. Salma" stays together).
4. The first **two** sentences are kept.

**`tag_topics(text)`**
1. The headline and summary are joined and lower-cased.
2. For each topic in the `TOPICS` dictionary, we check whether **any** keyword appears
   as a **whole word**: the regex `\bword\b` (`\b` = word boundary), so `tea` does
   not match `team`.
3. Every matching topic is kept, so an article can have several (`['health', 'politics']`)
   or none (`[]`, shown as "other").

Keywords are in **English and Kinyarwanda** (e.g. agriculture: *maize, farmers* and
*ibigori, abahinzi*), because Umuseke writes in Kinyarwanda.

### 2.3 Saving without duplicates: `save_articles()`

1. Turn the list of dictionaries into a pandas table (`pd.DataFrame`).
2. Read the existing `headlines.parquet` (if any) and stack old + new rows (`pd.concat`).
3. **`drop_duplicates(subset="link", keep="first")`**: two rows with the same link are
   the same article; keep the one saved first. This is how **no article is saved twice**,
   and how we get "only articles since the last run": the feed shows its latest ~10
   articles every time, and the ones we already have are dropped.
4. Remove adverts (`ADVERT_SECTIONS`, e.g. Umuseke's *Izamamaza*).
5. **Apply the current rules again to all rows**: re-tag topics and clean sections.
   So if we add a keyword today, last week's articles get it too.
6. **`find_same_stories()`** fills the `same_story_as` column (see 2.4).
7. Sort newest first and write **Parquet** and **CSV**.

**Why both formats?** Parquet keeps types: `topics` stays a real list and `published`
stays a date with its time zone. CSV is plain text with no "list" type, so topics are
written as one string joined with `;` (e.g. `health;economy`).

### 2.4 The same story on two sites: `find_same_stories()`

1. **`headline_words()`**: the set of words in a headline that are longer than 3
   letters, without "rwanda" and "kigali".
2. **`similarity()`**: the **Jaccard similarity** = words in common ÷ all words.
   Names and numbers are the same in English and Kinyarwanda, so this works across languages.
3. Go through the articles from oldest to newest. An article is the same story as an
   earlier one if it comes from a **different site**, within **48 hours**, with
   similarity ≥ **0.3**. It then gets the earlier article's link in `same_story_as`.

Real example: KT Press "*Egypt's Salma Tammam crowned Africa's Business Heroes 2026
champion*" and Umuseke "*Salma Tammam ni we wegukanye irushanwa rya Africa's Business
Heroes 2026*" share 6 of 11 words → 0.55 → same story. Unrelated headlines score below 0.12.

## 3. The data file: `outputs/headlines.csv`

One row per article:

| Column | Example |
|---|---|
| `headline` | Rwanda Urges Africa to Become a Producer, Not Just a Market, for AI |
| `site` | Taarifa |
| `published` | `2026-12-03 16:58:22+02:00` (Kigali time; `+02:00` = UTC+2) |
| `section` | Tech |
| `author` | Staff Writer |
| `link` | https://taarifa.rw/2026/12/03/rwanda-urges-africa-… |
| `summary` | at most two sentences from the feed |
| `topics` | `politics`, or `health;economy` for several, or empty |
| `same_story_as` | empty, or the link of the first site that told the story |

## 4. `send_email.py`: the weekly report

`main()`:
1. `load_articles(start, end)` reads the Parquet file and keeps the **last 7 days**
   (both sides of the comparison are in Kigali time).
2. **`unique_stories()`** drops articles whose story another site already told, so
   **each story is counted once**. `other_sites()` remembers "also in Umuseke" for the listing.
3. **`topic_counts()`**: `explode()` turns a row with `['health', 'economy']` into two
   rows, then `value_counts()` counts per topic.
4. **`top_words()`**: all headlines and summaries → lower case → words with
   `re.findall(r"[a-z]+")` → drop stop words (English, Kinyarwanda, "Rwanda", month
   names) and words of 1–2 letters → `Counter.most_common(5)`.
5. **`articles_for_topic()`** lists the headlines of one topic.
6. The same content is built twice: **`build_email_body()`** (plain text) and
   **`build_email_html()`** (coloured version with inline styles and a `<table>`,
   because email apps strip `<style>` blocks and modern CSS layouts).
7. **`send_email()`** reads `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` and `REPORT_RECIPIENT`
   from `.env` (on a laptop) or GitHub Secrets (on Actions), builds an `EmailMessage`
   with both versions (`add_alternative`), and sends it through `smtp.gmail.com` port
   465 with SSL. `--dry-run` prints the text instead of sending.

The password is never in the code. `.env` is in `.gitignore`.

## 5. `app.py`: the dashboard

Streamlit runs the whole file from top to bottom **every time someone clicks**
something. So:

1. **`load_data()`** reads the Parquet file once and keeps it in a cache
   (`@st.cache_data`). The file's modified time is part of the cache key, so when
   `collect.py` writes new data, the cache refreshes.
2. **`sidebar_filters()`** draws the date range (default: last 7 days), site, topic
   and search box, and returns the choices.
3. **`filter_choices()`** (site, topic, search) and **`filter_dates()`** (date range)
   build a True/False column per filter and combine them with **AND**. The search looks
   in the headline, summary, topics, section, site and author, ignoring upper/lower case.
4. Four tabs:
   - **Overview**: KPI cards, "Key findings" sentences, and charts grouped by question
     (what / when / who). Charts about topics and words use **unique stories**;
     charts about sites use all articles.
   - **Explore**: the full table (all fields, clickable links), a CSV download, and
     headlines grouped by topic.
   - **Weekly email preview**: calls the **same** `build_email_html()` and
     `build_email_body()` from `send_email.py`, so the preview is exactly what is sent.
   - **Documentation**: this project's written documentation (README, this walkthrough,
     methodology), one sub-tab each.
5. A **Slides** button at the bottom of the sidebar opens the project presentation, one
   slide at a time (content in `src/documentation.py`). The sidebar then lists the slides
   grouped by section (problem and solution, the six phases, conclusion), with a Markdown
   download and a **Back to dashboard** button; Previous/Next buttons move through them.

The dashboard imports its numbers from `send_email.py` (`topic_counts`, `top_words`,
`unique_stories`), so the email and the dashboard can never disagree.

## 6. Scheduling: `.github/workflows/`

| Workflow | When (Kigali) | cron (UTC) | What it does |
|---|---|---|---|
| `collect.yml` | 07:00 and 19:00 daily | `0 5,17 * * *` | run `collect.py`, then **commit the data back** to the repo |
| `weekly_email.yml` | Monday 08:00 | `0 6 * * 1` | run `send_email.py` with the Gmail secrets |
| `tests.yml` | every push | — | run the 12 tests with `pytest` |

GitHub's cron is in **UTC**; Kigali is UTC+2, so we subtract 2 hours. Each run starts on
a fresh, empty machine, so the data has to be committed back. Otherwise the next run
would forget everything. Streamlit Cloud redeploys after each commit, so the website
shows new headlines twice a day.

## 7. Tests: `tests/test_tracker.py`

Small examples with known answers: UTC→Kigali conversion, bad dates, summary cleaning,
"Dr." rule, section labels, whole-word topics ("tea" ≠ "team"), several topics,
Kinyarwanda keywords, same-story detection (and *not* for the same site or after 48 h),
counting a story once, and stop words. Run them with `pytest`.

## 8. Questions you may be asked

**Why RSS and not scraping?** The brief asks for it: a feed is structured, small, and
kinder to the site. We read only the feed, never the article pages.

**How do you avoid saving an article twice?** The link is the unique key:
`drop_duplicates(subset="link")` after joining old and new data.

**How do you handle different date formats and time zones?** Every date goes through
`to_kigali_time()`: one parser, then one conversion to Africa/Kigali, before any comparison.

**Why Parquet?** It keeps data types (lists, time zones), is compressed and fast.
CSV is kept as a readable copy.

**Why GitHub Actions and not cron?** No laptop has to stay on; it is free and logged.
Downsides: cron is in UTC, runs can start a few minutes late, and the data must be
committed back after each run.

**What are the limits?** Feeds list only ~10 recent articles, so a very busy site can
publish more than we see between two runs. Keyword tagging matches words, not meaning.
Same-story detection only compares headline words. See `docs/methodology.md`.
