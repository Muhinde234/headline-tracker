"""The project documentation as a list of slides, shown in the dashboard's Documentation tab.

Each slide is a dict with a title and a Markdown body; some also have a diagram (Graphviz DOT).
slides_markdown() joins them into one Markdown file, ready to turn into a PowerPoint
(e.g. paste slide by slide, or run: pandoc slides.md -o slides.pptx).
"""
from collect import FEEDS, PAUSE_SECONDS, SAME_STORY_THRESHOLD, SAME_STORY_WINDOW, TIMEOUT, TOPICS

PIPELINE_DOT = """
digraph {
    rankdir=LR; bgcolor="transparent";
    node [shape=box, style="rounded,filled", fillcolor="#E6F1F7", color="#0B6E99",
          fontname="Helvetica", fontsize=12, margin="0.2,0.1"];
    edge [color="#5F6B7A", fontname="Helvetica", fontsize=10];
    feeds   [label="News sites\\n(RSS feeds)\\nKT Press · Taarifa · Umuseke"];
    collect [label="src/collect.py\\nfetch → clean → tag topics\\n→ find same stories"];
    data    [label="outputs/headlines.parquet\\n(+ headlines.csv)", shape=cylinder, fillcolor="#FFF4D6", color="#F2A900"];
    email   [label="src/send_email.py\\nweekly email (Gmail)"];
    app     [label="src/app.py\\ndashboard (Streamlit)"];
    feeds -> collect [label="07:00 & 19:00 Kigali"];
    collect -> data;
    data -> email [label="Monday 08:00"];
    data -> app [label="any time"];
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
    {
        "title": "Rwanda News Headlines Tracker",
        "body": (
            "**What is Rwanda talking about this week?**\n\n"
            "An automatic system that collects headlines from Rwandan news sites twice a day, "
            "tags them by topic, and sends a weekly summary email.\n\n"
            "Group project · *Big Data Analytics with Python* · AIMS Rwanda"
        ),
    },
    {
        "title": "The problem",
        "body": (
            "- A policy research institute in Kigali wants to know **what the news is about each week**: "
            "agriculture, health, exams, …\n"
            "- Today an **intern reads the news sites by hand** every Friday.\n"
            "- This is slow, depends on one person, and leaves no data to compare week to week.\n\n"
            "**Our goal:** do that work automatically, every day, and keep the data."
        ),
    },
    {
        "title": "What the system does",
        "body": (
            "1. **Collects** headlines from 3 news sites' RSS feeds, twice a day.\n"
            "2. **Cleans** each article: Kigali time, a short summary, section, author.\n"
            "3. **Tags topics** with our own English + Kinyarwanda keyword list.\n"
            "4. **Spots the same story** told by two sites (even in two languages).\n"
            "5. **Saves** everything with no duplicates (Parquet + CSV).\n"
            "6. **Emails** a weekly report every Monday.\n"
            "7. **Shows** it all in this dashboard."
        ),
    },
    {
        "title": "Architecture: three scripts, one data file",
        "diagram": PIPELINE_DOT,
        "body": (
            "| File | Job | Who runs it |\n|---|---|---|\n"
            "| `src/collect.py` | Fetch the feeds, clean every article, save it | GitHub Actions, twice a day |\n"
            "| `src/send_email.py` | Build the weekly report and email it | GitHub Actions, every Monday |\n"
            "| `src/app.py` | Show the saved data as charts and tables | Streamlit |\n\n"
            "Only `collect.py` talks to the internet. The email and the dashboard only read the data file."
        ),
    },
    {
        "title": "Data sources",
        "body": (
            feeds_table() + "\n\n"
            "- We use **RSS feeds**, not web scraping: structured, small and kinder to the sites.\n"
            "- Also tried: Kigali Today (its feed has no dates) and IGIHE (no feed found).\n"
            "- Adverts (Umuseke's *Izamamaza* section) are skipped."
        ),
    },
    {
        "title": "Collecting politely",
        "body": (
            "- Check each site's **`robots.txt`** before reading its feed.\n"
            "- Send a **User-Agent** that says who we are (AIMS Rwanda student project).\n"
            f"- Wait at most **{TIMEOUT} s** for a site, and pause **{PAUSE_SECONDS} s** between sites.\n"
            "- If one site fails (timeout, 403, no internet), the error is logged and "
            "**the other sites are still collected**.\n"
            "- We never open the article pages and never store the full article text."
        ),
    },
    {
        "title": "Cleaning each article",
        "body": (
            "| Field | Where it comes from | What we do |\n|---|---|---|\n"
            "| headline | `<title>` | trim spaces |\n"
            "| published | `<pubDate>` | parse the RSS date, convert to **Kigali time (UTC+2)** |\n"
            "| section | first `<category>` | skip layout labels like *big-story* |\n"
            "| author | `<dc:creator>` | as given |\n"
            "| link | `<link>` | **unique key** |\n"
            "| summary | `<description>` | remove HTML, drop the \"The post … appeared first on\" line, keep **max 2 sentences** |\n"
            "| topics | headline + summary | keyword matching (next slide) |\n\n"
            "Sentence splitting keeps \"Dr.\", \"Mr.\", \"Prof.\" together."
        ),
    },
    {
        "title": "Tagging topics",
        "body": (
            topics_table() + "\n\n"
            "- Keywords in **English and Kinyarwanda** (e.g. *farmers* and *abahinzi*).\n"
            "- Whole-word match only: `tea` does **not** match `team`.\n"
            "- An article can have several topics; one with none is counted as **other**.\n"
            "- Topics are recomputed for all saved articles on every run, so a new keyword also applies to old articles."
        ),
    },
    {
        "title": "The same story on two sites",
        "body": (
            "Two articles are the **same story** when:\n"
            "- they come from **different sites**,\n"
            f"- were published within **{SAME_STORY_WINDOW.total_seconds() / 3600:.0f} hours** of each other,\n"
            f"- and their headlines share at least **{SAME_STORY_THRESHOLD:.0%} of their words** "
            "(Jaccard similarity = words in common ÷ all words).\n\n"
            "Names and numbers are the same in both languages, so it works **across English and Kinyarwanda**.\n\n"
            "*Example:* KT Press \"Egypt's Salma Tammam crowned Africa's Business Heroes 2026 champion\" and "
            "Umuseke \"Salma Tammam ni we wegukanye irushanwa rya Africa's Business Heroes 2026\" → "
            "**55% similar** → one story. Unrelated headlines score below 12%.\n\n"
            "Reports count each story **once** and say \"also in …\"."
        ),
    },
    {
        "title": "Storing the data",
        "body": (
            "- New articles are added to `outputs/headlines.parquet`.\n"
            "- **No duplicates:** old + new rows are joined, then `drop_duplicates(subset=\"link\")`.\n"
            "- **Parquet** keeps data types (topics stay a list, dates keep their time zone) and is compressed.\n"
            "- **CSV** copy for easy reading (topics joined as `health;economy`).\n\n"
            "| Column | Example |\n|---|---|\n"
            "| headline | Rwanda Urges Africa to Become a Producer, Not Just a Market, for AI |\n"
            "| site | Taarifa |\n"
            "| published | 2026-12-03 16:58:22+02:00 |\n"
            "| topics | `politics` or `health;economy` |\n"
            "| same_story_as | empty, or the link of the first telling |"
        ),
    },
    {
        "title": "The weekly email",
        "body": (
            "Every Monday at 08:00 (Kigali), `send_email.py` takes the **last 7 days** and sends:\n"
            "- the number of stories **per topic**,\n"
            "- the **5 most used words** (without stop words like *the*, *kandi*, *Rwanda*),\n"
            "- the **headlines grouped by topic**, with \"also in …\" for shared stories.\n\n"
            "Sent through Gmail (SMTP, SSL, port 465) with an **app password** kept in `.env` or "
            "GitHub Secrets, never in the code. Both an HTML and a plain-text version are sent. "
            "`--dry-run` prints it instead of sending."
        ),
    },
    {
        "title": "The dashboard",
        "body": (
            "Built with **Streamlit** and **Plotly**. Filters on the left: dates, site, topic, search.\n\n"
            "- **Overview:** KPI cards, key findings in plain words, and charts grouped by question: "
            "*what* is the news about, *when* is it published, *who* publishes it.\n"
            "- **Explore:** the full table with links, a CSV download, headlines by topic.\n"
            "- **Weekly email preview:** the email exactly as it is sent.\n"
            "- **Documentation:** these slides.\n\n"
            "The dashboard uses the **same functions** as the email, so the two can never disagree."
        ),
    },
    {
        "title": "Scheduling with GitHub Actions",
        "body": (
            "| Workflow | When (Kigali) | cron (UTC) | What it does |\n|---|---|---|---|\n"
            "| `collect.yml` | 07:00 and 19:00 daily | `0 5,17 * * *` | run `collect.py`, commit the data back |\n"
            "| `weekly_email.yml` | Monday 08:00 | `0 6 * * 1` | run `send_email.py` |\n"
            "| `tests.yml` | every push | — | run the tests |\n\n"
            "- GitHub's cron is in **UTC**; Kigali is UTC+2, so we subtract 2 hours.\n"
            "- Each run starts on a fresh machine, so the data is **committed back** to the repo.\n"
            "- Why not cron on a laptop? No computer has to stay switched on; it is free and logged."
        ),
    },
    {
        "title": "Testing",
        "body": (
            "12 automated tests (`pytest`), run on GitHub after every push. They check:\n"
            "- UTC → Kigali time conversion and bad dates,\n"
            "- summary cleaning and the \"Dr.\" rule,\n"
            "- section labels,\n"
            "- whole-word topics (\"tea\" ≠ \"team\"), several topics, Kinyarwanda keywords,\n"
            "- same-story detection (and *not* for the same site or after 48 h),\n"
            "- counting a story once, and stop words."
        ),
    },
    {
        "title": "Data and ethics",
        "body": (
            "- We store only the **headline, a summary of at most two sentences and the link**.\n"
            "- The full articles stay on the news sites: they belong to the newspapers.\n"
            "- RSS feeds only, `robots.txt` respected, User-Agent that identifies us, pauses between requests.\n"
            "- Passwords are never in the code (`.env` is in `.gitignore`)."
        ),
    },
    {
        "title": "Limitations and next steps",
        "body": (
            "**Limitations**\n"
            "- Each feed lists only its latest ~10 articles: a very busy site can publish more between two runs.\n"
            "- Keyword tagging matches words, not meaning, so some articles get a wrong topic.\n"
            "- Same-story detection only compares headline words.\n"
            "- Fewer Kinyarwanda keywords than English ones (*ubuzima* means both \"health\" and \"life\").\n\n"
            "**Next steps**\n"
            "- Add more news sites and collect more often.\n"
            "- Use a language model or classifier for topics instead of keywords.\n"
            "- Compare topics week to week to spot trends."
        ),
    },
    {
        "title": "Tools we used",
        "body": (
            "| Need | Tool |\n|---|---|\n"
            "| Download feeds | `requests`, `feedparser` |\n"
            "| Clean HTML | `BeautifulSoup` |\n"
            "| Tables and files | `pandas`, Parquet (`pyarrow`) |\n"
            "| Dashboard and charts | `streamlit`, `plotly` |\n"
            "| Email | Python `smtplib` + Gmail |\n"
            "| Scheduling | GitHub Actions |\n"
            "| Tests | `pytest` |\n"
            "| Project layout | World Bank project template |"
        ),
    },
]


def slides_markdown(live_numbers=None):
    """All slides as one Markdown file, one slide per section, separated by '---'.

    live_numbers is optional Markdown about the current data, added as its own slide.
    """
    slides = list(SLIDES)
    if live_numbers:
        slides.insert(-2, {"title": "The data so far", "body": live_numbers})
    parts = []
    for slide in slides:
        text = f"# {slide['title']}\n\n{slide['body']}"
        if "diagram" in slide:
            text += "\n\n*(Diagram: see the Architecture slide in the dashboard.)*"
        parts.append(text)
    return "\n\n---\n\n".join(parts) + "\n"
