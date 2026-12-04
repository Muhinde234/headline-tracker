"""The project documentation as slides, opened from the "Slides" button in the dashboard's sidebar.

The slides follow the six phases of the data lifecycle: Collect, Store, Clean, Analyze,
Share results, Decide. Each slide is a dict with a section, a title, a Markdown body and,
optionally, a diagram (Graphviz DOT). The slide with "live": True gets its body from the
current data. slides_markdown() joins all slides into one Markdown file, ready to turn into
a PowerPoint (e.g. paste slide by slide, or run: pandoc slides.md -o slides.pptx).
"""
from collect import FEEDS, PAUSE_SECONDS, SAME_STORY_THRESHOLD, SAME_STORY_WINDOW, TIMEOUT, TOPICS

PHASES = ["Collect", "Store", "Clean", "Analyze", "Share results", "Decide"]

# Who presents each section of the deck (sections not listed yet have no presenter shown).
PRESENTERS = {
    "Problem and solution": "Pole MULEYA",
    "Collect": "Pole MULEYA",
    "Store": "UFITINEMA Fidelia",
    "Clean": "ISHIMWE Yvette",
    "Analyze": "RANDRIAMAMONJY Tokiniaina",
    "Share results": "IGIRIMPUHWE Dositha",
    "Decide": "IGIRIMPUHWE Dositha",
    "Conclusion": "IGIRIMPUHWE Dositha",
}

PIPELINE_DOT = """
digraph {
    rankdir=LR; bgcolor="transparent";
    node [shape=box, style="rounded,filled", fillcolor="#E6F1F7", color="#0B6E99",
          fontname="Helvetica", fontsize=12, margin="0.2,0.1"];
    edge [color="#5F6B7A", fontname="Helvetica", fontsize=10];
    feeds   [label="News sites (RSS feeds)\\nKT Press · Taarifa · Umuseke"];
    collect [label="src/collect.py\\n1 Collect · 3 Clean · 4 Analyze\\n(topics, same story)"];
    data    [label="outputs/headlines.parquet\\n(+ headlines.csv)\\n2 Store", shape=cylinder, fillcolor="#FFF4D6", color="#F2A900"];
    email   [label="src/send_email.py\\n4 Analyze (counts, words)\\n5 Share: weekly email"];
    app     [label="src/app.py\\n4 Analyze · 5 Share\\ndashboard"];
    people  [label="Research institute\\n6 Decide", fillcolor="#E8F5E9", color="#2E7D32"];
    feeds -> collect [label="07:00 & 19:00 Kigali"];
    collect -> data;
    data -> email [label="Monday 08:00"];
    data -> app [label="any time"];
    email -> people;
    app -> people;
}
"""


def feeds_table():
    """Markdown table of the news sites we read."""
    languages = {"Umuseke": "Kinyarwanda"}
    rows = [f"| {site} | {languages.get(site, 'English')} | {url} |" for site, url in FEEDS.items()]
    return "| Site | Language | RSS feed |\n|---|---|---|\n" + "\n".join(rows)


def topics_table():
    """Markdown table of the topics, with the number of keywords and a few examples."""
    rows = [
        f"| {topic.title()} | {len(words)} | {', '.join(words[:6])}, … |"
        for topic, words in TOPICS.items()
    ]
    return "| Topic | Keywords | Examples |\n|---|---|---|\n" + "\n".join(rows)


SLIDES = [
    # ---------- Part 1: Problem and solution ----------
    {
        "section": "Problem and solution",
        "title": "Rwanda News Headlines Tracker",
        "body": (
            "**Which topics dominate Rwanda's news, week by week?**\n\n"
            "An automatic system that collects headlines from Rwandan news sites twice a day, "
            "tags them by topic, and sends a weekly summary email.\n\n"
            "Group project · *Big Data Analytics with Python* · AIMS Rwanda\n\n"
            "**Team:** Pole MULEYA · UFITINEMA Fidelia · ISHIMWE Yvette · "
            "RANDRIAMAMONJY Tokiniaina · IGIRIMPUHWE Dositha"
        ),
    },
    {
        "section": "Problem and solution",
        "title": "Problem statement",
        "body": (
            "A policy research institute in Kigali needs to know, **week by week, which topics dominate "
            "Rwanda's news**, such as agriculture, health or education. Today an **intern reads the news "
            "sites by hand** once a week and writes a summary note. This is **slow**, **depends on one "
            "person**, **misses articles**, and **can't be checked or compared over time**.\n\n"
            "| Weakness today | Our answer |\n|---|---|\n"
            "| Slow | Collected automatically twice a day; the summary email is sent every Monday |\n"
            "| Depends on one person | Runs on GitHub Actions: no person and no laptop needed |\n"
            "| Misses articles | Reads every article in 3 sites' feeds, twice a day, with no duplicates |\n"
            "| Can't be checked or compared over time | Every article is stored with its link and date, "
            "so any number can be checked and weeks can be compared |"
        ),
    },
    {
        "section": "Problem and solution",
        "title": "Objectives",
        "body": (
            "**Main objective:** replace the weekly manual reading with an automatic, reliable and "
            "checkable picture of what Rwanda's news is about.\n\n"
            "**Specific objectives**\n"
            "1. **Collect** headlines from several Rwandan news sites (English and Kinyarwanda) "
            "automatically, twice a day, respecting the sites' rules.\n"
            "2. **Store** every article once, with its link and date, to build a history that can be checked.\n"
            "3. **Clean** the data: plain-text summaries, one time zone (Kigali), no duplicates or adverts.\n"
            "4. **Analyze** it: tag each article with topics and count the same story once, even across languages.\n"
            "5. **Share** the results every week by email and at any time in a dashboard.\n"
            "6. Help the institute **decide** which topics to follow, from evidence instead of one person's reading."
        ),
    },
    {
        "section": "Problem and solution",
        "title": "Our solution: the six phases of the data lifecycle",
        "body": (
            "| Phase | What we do | Tools |\n|---|---|---|\n"
            "| **1. Collect** | Read the RSS feeds of 3 sites, twice a day, politely | `requests`, `feedparser`, "
            "`urllib.robotparser`, GitHub Actions |\n"
            "| **2. Store** | Save every article once, keep the history | `pandas`, Parquet (`pyarrow`), CSV, Git |\n"
            "| **3. Clean** | Remove HTML, 2-sentence summary, Kigali time, drop adverts and duplicates | "
            "`BeautifulSoup`, `re`, `email.utils`, `zoneinfo`, `pandas` (`drop_duplicates`) |\n"
            "| **4. Analyze** | Tag topics, find the same story on two sites, count topics and words | "
            "`re`, Jaccard similarity, `pandas`, `collections.Counter` |\n"
            "| **5. Share results** | Weekly email and interactive dashboard | `smtplib` + Gmail, "
            "`streamlit`, `plotly`, GitHub Actions |\n"
            "| **6. Decide** | The institute sees what the news focuses on and chooses where to look next | "
            "Dashboard filters and key findings, weekly email |\n\n"
            "Across all phases: `pytest` (tests), GitHub (version control), World Bank project template."
        ),
    },
    {
        "section": "Problem and solution",
        "title": "Architecture: where each phase happens",
        "diagram": PIPELINE_DOT,
        "body": (
            "| File | Phases | Who runs it |\n|---|---|---|\n"
            "| `src/collect.py` | Collect, Clean, Analyze (topics, same story), Store | GitHub Actions, twice a day |\n"
            "| `src/send_email.py` | Analyze (counts, words), Share | GitHub Actions, every Monday |\n"
            "| `src/app.py` | Analyze, Share | Streamlit, any time |\n\n"
            "Only `collect.py` talks to the internet. The email and the dashboard only read the data file.\n\n"
            "*Note:* in the code each article is **cleaned as it arrives, before it is stored** "
            "(`clean_entry()`), so we never keep raw, messy data. A second clean-up "
            "(duplicates, adverts) runs when saving."
        ),
    },
    # ---------- Phase 1: Collect ----------
    {
        "section": "Collect",
        "title": "Collect: overview",
        "body": (
            "| | |\n|---|---|\n"
            "| **Goal** | Get every new headline from Rwandan news sites, automatically and politely |\n"
            "| **Input** | The RSS feeds of 3 news sites |\n"
            "| **Output** | A list of articles (headline, date, section, author, link, summary) passed on to be "
            "cleaned and stored |\n"
            "| **When** | Twice a day: 07:00 and 19:00 Kigali time |\n"
            "| **Tools** | `requests`, `feedparser`, `urllib.robotparser`, `time`, GitHub Actions |\n"
            "| **Code** | `src/collect.py`: `collect_all()`, `allowed_by_robots()`, `fetch_feed()`; "
            "`.github/workflows/collect.yml` |\n\n"
            "**Why RSS and not web scraping?** A feed is made by the site *to be read by programs*: "
            "it is structured, small, stable, and much kinder to the site's servers than downloading web pages."
        ),
    },
    {
        "section": "Collect",
        "title": "Where the data comes from",
        "body": (
            feeds_table() + "\n\n"
            "- **Two languages:** English and Kinyarwanda, so we see more of Rwanda's news than an "
            "English-only reading.\n"
            "- **Also tried:** Kigali Today (its feed has no dates) and IGIHE (no feed found), so they were left out.\n"
            "- Each feed lists the site's **latest ~10 articles**."
        ),
    },
    {
        "section": "Collect",
        "title": "How we collect, step by step",
        "body": (
            "For each site, `collect_all()` does:\n\n"
            "| Step | What happens | Tool |\n|---|---|---|\n"
            f"| 1. Wait | Pause **{PAUSE_SECONDS} s** between two sites, so we never hit servers quickly | `time.sleep` |\n"
            "| 2. Ask permission | Read the site's **`robots.txt`** and check our program is allowed to read the feed | "
            "`urllib.robotparser` |\n"
            "| 3. Download | Get the feed with a **User-Agent** that says who we are "
            f"(\"AIMS-Rwanda-HeadlineTracker… student project\") and a **{TIMEOUT} s timeout** | `requests` |\n"
            "| 4. Read | Turn the feed's XML into Python objects, one per article | `feedparser` |\n"
            "| 5. Pass on | Each article goes to the Clean phase (`clean_entry()`) | Python |\n\n"
            "**If a site fails** (timeout, error 403/404/500, no internet), the error is logged and "
            "**the other sites are still collected**: one broken site never stops the run."
        ),
    },
    {
        "section": "Collect",
        "title": "What we receive: one raw feed item",
        "body": (
            "This is what one article looks like inside the feed (shortened and simplified):\n"
            "```xml\n"
            "<item>\n"
            "  <title>Egypt's Salma Tammam crowned Africa's Business Heroes 2026 champion</title>\n"
            "  <link>https://www.ktpress.rw/2026/12/...</link>\n"
            "  <dc:creator>KT Press Staff Writer</dc:creator>\n"
            "  <pubDate>Wed, 02 Dec 2026 19:02:39 +0000</pubDate>\n"
            "  <category>big-story</category>\n"
            "  <category>Business</category>\n"
            "  <description><![CDATA[<p>Egyptian entrepreneur Dr. Salma Tammam ...</p>\n"
            "    <p>The post Egypt's Salma Tammam ... appeared first on KT PRESS.</p>]]></description>\n"
            "  <content:encoded>... the full article ...</content:encoded>\n"
            "</item>\n"
            "```\n"
            "It is **not ready to use**: the date is text in UTC, the summary is HTML with a credit line, "
            "*big-story* is a layout label, not a section, and the full article is there but **must not be kept**. "
            "Fixing this is the job of the next phases."
        ),
    },
    {
        "section": "Collect",
        "title": "When we collect: GitHub Actions",
        "body": (
            "| Workflow | When (Kigali) | cron (UTC) | What it does |\n|---|---|---|---|\n"
            "| `collect.yml` | 07:00 and 19:00 daily | `0 5,17 * * *` | run `collect.py`, commit the data back |\n\n"
            "- **GitHub Actions** runs our script on GitHub's own computers, on a schedule.\n"
            "- GitHub's cron is in **UTC**; Kigali is UTC+2, so we subtract 2 hours (07:00 Kigali = 05:00 UTC).\n"
            "- **Why twice a day?** Each feed only shows ~10 articles; collecting often means fewer are missed.\n"
            "- **Why not cron on a laptop?** No computer has to stay switched on; it is free and every run is logged.\n"
            "- We can also start it by hand: *Actions → Collect headlines → Run workflow*."
        ),
    },
    # ---------- 2. Store ----------
    {
        "section": "Store",
        "title": "One data file, kept in two formats",
        "body": (
            "All articles go into **`outputs/headlines.parquet`**, with a copy in **`outputs/headlines.csv`**.\n\n"
            "| Format | Why |\n|---|---|\n"
            "| **Parquet** (`pandas` + `pyarrow`) | Keeps data types: topics stay a **list**, dates keep their "
            "**time zone**. Compressed and fast. |\n"
            "| **CSV** | Plain text anyone can open in Excel. Topics are joined as `health;economy`. |\n\n"
            "**Keeping the history:** every GitHub Actions run starts on an empty machine, so after collecting, "
            "the workflow **commits the data file back to the repository** with Git. Otherwise the next run "
            "would forget everything."
        ),
    },
    {
        "section": "Store",
        "title": "What one row looks like",
        "body": (
            "| Column | Example |\n|---|---|\n"
            "| headline | Rwanda Urges Africa to Become a Producer, Not Just a Market, for AI |\n"
            "| site | Taarifa |\n"
            "| published | 2026-12-03 16:58:22+02:00 (Kigali time) |\n"
            "| section | Tech |\n"
            "| author | Staff Writer |\n"
            "| link | https://taarifa.rw/2026/12/03/… (the **unique key**) |\n"
            "| summary | at most two sentences from the feed |\n"
            "| topics | `politics`, or `health;economy`, or empty (= other) |\n"
            "| same_story_as | empty, or the link of the first site that told the story |"
        ),
    },
    # ---------- 3. Clean ----------
    {
        "section": "Clean",
        "title": "Cleaning each article",
        "body": (
            "| Field | Raw from the feed | After cleaning | Tool |\n|---|---|---|---|\n"
            "| summary | HTML with `<p>` tags and a \"The post … appeared first on\" line | "
            "plain text, max 2 sentences | `BeautifulSoup`, `re` |\n"
            "| published | text: `Wed, 02 Dec 2026 19:02:39 +0000` | a real date in **Kigali time** | "
            "`email.utils`, `zoneinfo` |\n"
            "| section | first `<category>`, sometimes a layout label like *big-story* | real section or empty | Python |\n"
            "| headline | `<title>` with extra spaces | trimmed | Python |\n"
            "| all rows | the same article in many runs; adverts | each article once, no adverts | "
            "`pandas` (`drop_duplicates`) |\n\n"
            "Anything not in this table is thrown away, in particular the full article text."
        ),
    },
    {
        "section": "Clean",
        "title": "BeautifulSoup: removing the HTML",
        "body": (
            "**Problem:** the feed's summary is web-page code, not plain text.\n\n"
            "**Before:** `<p>Rwanda Urges Africa to Become a Producer… The minister said…</p>`"
            "`<p>The post … appeared first on Taarifa.</p>`\n\n"
            "**What we do** in `make_summary()`:\n"
            "```python\n"
            "soup = BeautifulSoup(html, \"html.parser\")\n"
            "paragraphs = [p.get_text() for p in soup.find_all(\"p\")]\n"
            "```\n"
            "then drop the paragraph starting with \"The post \" (the site's credit line).\n\n"
            "**After:** `Rwanda Urges Africa to Become a Producer… The minister said…`\n\n"
            "BeautifulSoup reads HTML the way a browser does, so we can keep just the text."
        ),
    },
    {
        "section": "Clean",
        "title": "re: cutting the summary to two sentences",
        "body": (
            "`re` (regular expressions, built into Python) describes **patterns** in text.\n\n"
            "A sentence ends at `.` `!` or `?` followed by a space, **except** after `Dr.`, `Mr.`, `Mrs.`, `Ms.`, `Prof.`:\n"
            "```text\n"
            "\"Dr. Salma won the prize. She is from Egypt. More text…\"\n"
            "→ [\"Dr. Salma won the prize.\", \"She is from Egypt.\", \"More text…\"]\n"
            "```\n"
            "We keep the first **two** sentences. Without the exception, \"Dr.\" would become a sentence of its own.\n\n"
            "(`re` is used again in the Analyze phase to match topic keywords.)"
        ),
    },
    {
        "section": "Clean",
        "title": "email.utils and zoneinfo: one clock for all dates",
        "body": (
            "**Problem 1:** feeds write dates as text, e.g. `Wed, 02 Dec 2026 19:02:39 +0000`. "
            "Python cannot sort or compare that.\n\n"
            "**`email.utils`** — RSS borrowed its date format from email, so Python's email tools can read it:\n"
            "```python\n"
            "parsedate_to_datetime(\"Wed, 02 Dec 2026 19:02:39 +0000\")  # → 2026-12-02 19:02:39 UTC\n"
            "```\n"
            "A broken date gives `None` instead of a crash.\n\n"
            "**Problem 2:** sites use different time zones (`+0000`, `+0200`), so times cannot be compared directly.\n\n"
            "**`zoneinfo`** converts every date to Kigali time, once, when it is collected:\n"
            "```python\n"
            "published.astimezone(ZoneInfo(\"Africa/Kigali\"))  # → 2026-12-02 21:02+02:00\n"
            "```\n"
            "After that, \"last 7 days\", \"articles per day\" and \"within 48 hours\" are always correct."
        ),
    },
    {
        "section": "Clean",
        "title": "pandas drop_duplicates: each article saved once",
        "body": (
            "**Problem:** each feed shows its latest ~10 articles, and we collect twice a day, "
            "so most articles appear in several runs:\n"
            "```text\n"
            "Monday 07:00 run:  A B C D E F G H I J\n"
            "Monday 19:00 run:      C D E F G H I J K L   ← C…J again\n"
            "```\n"
            "**What we do** in `save_articles()`:\n"
            "```python\n"
            "combined = pd.concat([old, new])\n"
            "combined = combined.drop_duplicates(subset=\"link\", keep=\"first\")\n"
            "```\n"
            "- `subset=\"link\"`: same link = same article (the link is our unique key).\n"
            "- `keep=\"first\"`: keep the copy saved first.\n\n"
            "**Result:** A … L, each article once. Adverts (Umuseke's *Izamamaza* section) are removed in the same step."
        ),
    },
    # ---------- 4. Analyze ----------
    {
        "section": "Analyze",
        "title": "Tagging topics",
        "body": (
            topics_table() + "\n\n"
            "- Keywords in **English and Kinyarwanda** (e.g. *farmers* and *abahinzi*).\n"
            "- `re` matches whole words only: `\\btea\\b` finds \"tea exports\" but **not** \"team\".\n"
            "- An article can have several topics; one with none is counted as **other**.\n"
            "- Topics are recomputed for all saved articles on every run, so a new keyword also applies to old articles."
        ),
    },
    {
        "section": "Analyze",
        "title": "The same story on two sites",
        "body": (
            "Two articles are the **same story** when:\n"
            "- they come from **different sites**,\n"
            f"- were published within **{SAME_STORY_WINDOW.total_seconds() / 3600:.0f} hours** of each other,\n"
            f"- and their headlines share at least **{SAME_STORY_THRESHOLD:.0%} of their words** "
            "(**Jaccard similarity** = words in common ÷ all words).\n\n"
            "Names and numbers are the same in both languages, so it works **across English and Kinyarwanda**.\n\n"
            "*Example:* KT Press \"Egypt's Salma Tammam crowned Africa's Business Heroes 2026 champion\" and "
            "Umuseke \"Salma Tammam ni we wegukanye irushanwa rya Africa's Business Heroes 2026\" → "
            "**55% similar** → one story. Unrelated headlines score below 12%."
        ),
    },
    {
        "section": "Analyze",
        "title": "Counting topics and words",
        "body": (
            "| Function | What it computes | Tools |\n|---|---|---|\n"
            "| `unique_stories()` | drops articles whose story another site already told, so **each story counts once** | `pandas` |\n"
            "| `topic_counts()` | stories per topic: `explode()` turns `['health', 'economy']` into two rows, "
            "then `value_counts()` | `pandas` |\n"
            "| `top_words()` | most used words in headlines and summaries, without stop words "
            "(*the*, *kandi*, *Rwanda*, month names) | `re.findall`, `collections.Counter` |\n"
            "| dashboard charts | stories per day, per hour, per site, topic × site | `pandas` `groupby`, `crosstab` |\n\n"
            "The email and the dashboard use **the same functions**, so their numbers can never disagree."
        ),
    },
    {
        "section": "Analyze",
        "title": "The data so far",
        "live": True,
        "body": "*(Filled in from the current data when the dashboard runs.)*",
    },
    # ---------- 5. Share results ----------
    {
        "section": "Share results",
        "title": "The weekly email",
        "body": (
            "Every **Monday at 08:00** (Kigali), GitHub Actions runs `send_email.py` "
            "(`weekly_email.yml`, cron `0 6 * * 1`) for the **last 7 days**:\n"
            "- number of stories **per topic**,\n"
            "- the **5 most used words**,\n"
            "- the **headlines grouped by topic**, with \"also in …\" for shared stories.\n\n"
            "| Tool | Job |\n|---|---|\n"
            "| `email.message.EmailMessage` | build the email, with an HTML and a plain-text version |\n"
            "| `smtplib` + Gmail | send it (`smtp.gmail.com`, port 465, SSL) |\n"
            "| `python-dotenv` / GitHub Secrets | read the address and **app password**, never written in the code |\n\n"
            "`--dry-run` prints the email instead of sending it."
        ),
    },
    {
        "section": "Share results",
        "title": "The dashboard",
        "body": (
            "Built with **Streamlit** (web page in Python) and **Plotly** (interactive charts). "
            "Filters on the left: dates, site, topic, search.\n\n"
            "- **Overview:** KPI cards, key findings in plain words, and charts grouped by question: "
            "*what* is the news about, *when* is it published, *who* publishes it.\n"
            "- **Explore:** the full table with links, a CSV download, headlines by topic.\n"
            "- **Weekly email preview:** the email exactly as it is sent.\n"
            "- **Documentation:** the project's written documentation (overview, code walkthrough, methodology).\n"
            "- **Slides** (button at the bottom of the sidebar): this presentation."
        ),
    },
    # ---------- 6. Decide ----------
    {
        "section": "Decide",
        "title": "From results to decisions",
        "body": (
            "The tracker does not decide by itself: it gives the **research institute** the evidence, "
            "every week, without anyone reading the sites by hand.\n\n"
            "| Question the institute asks | Where the answer is |\n|---|---|\n"
            "| What was the news about this week? | Email: stories per topic; dashboard: *Stories per topic* |\n"
            "| Is a topic growing or fading? | Dashboard: *Articles per day, by topic*, with the date filter |\n"
            "| Which site covers which topic? | Dashboard: *Which site covers which topic* |\n"
            "| What exactly was said about X? | Dashboard: search box and *Explore* tab, links to the articles |\n"
            "| Which stories were big enough for several sites? | \"also in …\" in the email and *Same story as* column |\n\n"
            "Example: if *agriculture* stories rise ahead of a planting season, the institute can choose to "
            "follow that topic more closely, and the intern's Friday reading time goes to analysis instead."
        ),
    },
    # ---------- Wrap-up ----------
    {
        "section": "Conclusion",
        "title": "Testing",
        "body": (
            "12 automated tests (`pytest`), run on GitHub after every push (`tests.yml`). They check:\n"
            "- **Clean:** UTC → Kigali time and bad dates, summary cleaning and the \"Dr.\" rule, section labels,\n"
            "- **Analyze:** whole-word topics (\"tea\" ≠ \"team\"), several topics, Kinyarwanda keywords,\n"
            "  same-story detection (and *not* for the same site or after 48 h), counting a story once, stop words."
        ),
    },
    {
        "section": "Conclusion",
        "title": "Data and ethics",
        "body": (
            "- We store only the **headline, a summary of at most two sentences and the link**.\n"
            "- The full articles stay on the news sites: they belong to the newspapers.\n"
            "- RSS feeds only, `robots.txt` respected, User-Agent that identifies us, pauses between requests.\n"
            "- Passwords are never in the code (`.env` is in `.gitignore`; GitHub Secrets online)."
        ),
    },
    {
        "section": "Conclusion",
        "title": "Limitations and next steps",
        "body": (
            "**Limitations**\n"
            "- *Collect:* each feed lists only its latest ~10 articles; a very busy site can publish more between two runs.\n"
            "- *Analyze:* keyword tagging matches words, not meaning, so some articles get a wrong topic.\n"
            "- *Analyze:* same-story detection only compares headline words.\n"
            "- *Analyze:* fewer Kinyarwanda keywords than English ones (*ubuzima* means both \"health\" and \"life\").\n\n"
            "**Next steps**\n"
            "- Add more news sites and collect more often.\n"
            "- Use a language model or classifier for topics instead of keywords.\n"
            "- Compare topics week to week to spot trends."
        ),
    },
]


def slide_label(slide):
    """'Phase 3 of 6 · Clean' for a slide in a phase, the section name otherwise, or ''."""
    section = slide.get("section", "")
    if section in PHASES:
        return f"Phase {PHASES.index(section) + 1} of {len(PHASES)} · {section}"
    return section


def presenter(slide):
    """The name of the person who presents this slide's section, or ''."""
    return PRESENTERS.get(slide.get("section"), "")


def with_live_numbers(live_numbers):
    """The slides, with the live slide's body replaced by the given Markdown."""
    return [{**slide, "body": live_numbers} if slide.get("live") else slide for slide in SLIDES]


def slides_markdown(live_numbers):
    """All slides as one Markdown file, one slide per section, separated by '---'."""
    parts = []
    for slide in with_live_numbers(live_numbers):
        label = slide_label(slide)
        text = f"# {slide['title']}\n\n" + (f"*{label}*\n\n" if label else "") + slide["body"]
        if "diagram" in slide:
            text += "\n\n*(Diagram: see this slide in the dashboard.)*"
        parts.append(text)
    return "\n\n---\n\n".join(parts) + "\n"
