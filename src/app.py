"""Streamlit dashboard for the Rwanda news headlines tracker.

Run:  streamlit run src/app.py
It only reads outputs/headlines.parquet; it never contacts the news sites.
"""
from datetime import datetime, time, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from collect import KIGALI, PARQUET_PATH, TOPICS
from send_email import (
    ACCENT, TOPIC_COLORS, articles_for_topic, build_email_body, build_email_html,
    build_subject, other_sites, top_words, topic_counts, unique_stories,
)

st.set_page_config(page_title="Rwanda Headlines Tracker", page_icon="📰", layout="wide")

SITE_COLORS = ["#0B6E99", "#F2A900", "#2E7D32", "#6A1B9A"]
CHART_HEIGHT = 360
CHART_CONFIG = {"displayModeBar": False}  # hide Plotly's toolbar for a cleaner look

CSS = """
<style>
.block-container {padding-top: 2rem;}
.hero {border-left: 6px solid #0B6E99; padding: 0.3rem 0 0.3rem 1rem; margin-bottom: 1.2rem;}
.hero-title {font-size: 2rem; font-weight: 700; color: #1F2933;}
.hero-subtitle {color: #5F6B7A; margin: 0.2rem 0 0.5rem;}
.pill {display: inline-block; padding: 0.15rem 0.75rem; border-radius: 999px;
       background: #E6F1F7; color: #0B6E99; font-size: 0.85rem;}
</style>
"""


@st.cache_data
def load_data(path, modified_time):
    """Read the Parquet file and make sure 'published' is in Kigali time.

    modified_time is not used inside: it is part of the cache key, so the
    cache is refreshed whenever collect.py rewrites the file.
    """
    df = pd.read_parquet(path)
    df["published"] = pd.to_datetime(df["published"], utc=True).dt.tz_convert(KIGALI)
    df["topics"] = df["topics"].apply(list)
    if "same_story_as" not in df.columns:  # file saved before same-story detection
        df["same_story_as"] = None
    return df.sort_values("published", ascending=False)


def escape_markdown(text):
    """Stop $ and [ ] in headlines from being read as maths or links by Markdown."""
    return str(text).replace("$", r"\$").replace("[", r"\[").replace("]", r"\]")


def matches_topics(article_topics, chosen):
    """True if the article has one of the chosen topics ('other' means no topic)."""
    if not article_topics:
        return "other" in chosen
    return any(topic in chosen for topic in article_topics)


def sidebar_filters(df):
    """Draw the sidebar filters and return (start, end, sites, topics, keyword)."""
    st.sidebar.header("Filters")
    today = datetime.now(KIGALI).date()
    first_day = df["published"].min().date()
    last_day = max(df["published"].max().date(), today)
    default_start = max(first_day, today - timedelta(days=6))

    dates = st.sidebar.date_input(
        "Published between", value=(default_start, last_day),
        min_value=first_day, max_value=last_day,
    )
    if len(dates) == 2:
        start, end = dates
    else:  # the user has clicked only the first day so far
        start = end = dates[0] if dates else last_day

    sites = st.sidebar.multiselect("News site", sorted(df["site"].unique()), placeholder="All sites")
    topics = st.sidebar.multiselect("Topic", [*TOPICS, "other"], placeholder="All topics")
    keyword = st.sidebar.text_input("Search headlines and summaries", placeholder="e.g. coffee")

    st.sidebar.divider()
    st.sidebar.caption(
        f"Sources: {', '.join(sorted(df['site'].unique()))} (RSS feeds). "
        "Only the headline, a short summary and the link are stored."
    )
    return start, end, sites, topics, keyword.strip()


def filter_choices(df, sites, topics, keyword):
    """Keep the articles from the chosen sites and topics that contain the keyword."""
    keep = pd.Series(True, index=df.index)
    if sites:
        keep &= df["site"].isin(sites)
    if topics:
        keep &= df["topics"].apply(matches_topics, chosen=topics)
    if keyword:
        text = df["headline"].fillna("") + " " + df["summary"].fillna("")
        keep &= text.str.contains(keyword, case=False, regex=False)
    return df[keep]


def filter_dates(df, start, end):
    """Keep the articles published between the start and end days (Kigali time)."""
    days = df["published"].dt.date
    return df[(days >= start) & (days <= end)]


def show_header(df):
    """Title, subtitle and the time of the newest article."""
    latest = df["published"].max()
    st.markdown(
        f"""<div class="hero">
<div class="hero-title">📰 Rwanda News Headlines Tracker</div>
<div class="hero-subtitle">What Rwandan news sites are talking about, collected twice a day from their RSS feeds.</div>
<span class="pill">Last updated: {latest:%a %d %b %Y, %H:%M} Kigali time</span>
</div>""",
        unsafe_allow_html=True,
    )


def show_kpis(period, chosen):
    """Four metric cards. 'New in last 24 h' ignores the date filter but not the others."""
    now = datetime.now(KIGALI)
    published = chosen["published"]
    last_24h = (published > now - timedelta(hours=24)).sum()
    previous_24h = ((published > now - timedelta(hours=48)) & (published <= now - timedelta(hours=24))).sum()
    stories = unique_stories(period)
    counts = topic_counts(stories)
    top_topic = f"{counts.index[0].title()} ({counts.iloc[0]})" if len(counts) else "–"

    cards = st.columns(4)
    cards[0].metric(
        "Articles in range", len(period), border=True,
        help=f"{len(stories)} different stories: a story told by several sites counts once.",
    )
    cards[1].metric("News sources", period["site"].nunique(), border=True)
    cards[2].metric("Top topic", top_topic, border=True)
    cards[3].metric(
        "New in last 24 h", int(last_24h), delta=int(last_24h - previous_24h), border=True,
        help="The delta compares with the 24 hours before that.",
    )


def style_chart(fig, title, x_title=None, y_title=None, legend=False):
    """Give every chart the same title, size, margins and background."""
    fig.update_layout(
        title=title, xaxis_title=x_title, yaxis_title=y_title, height=CHART_HEIGHT,
        showlegend=legend, margin=dict(l=10, r=10, t=50, b=10),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def explode_topics(df):
    """One row per (article, topic); articles without a topic get 'other'."""
    return df.assign(topic=df["topics"].apply(lambda t: t or ["other"])).explode("topic")


def topic_chart(df):
    """Horizontal bars of articles per topic, biggest at the top, with count and share."""
    counts = topic_counts(df).sort_values()
    labels = [f"{count}  ({count / len(df):.0%})" for count in counts.values]
    fig = px.bar(
        x=counts.values, y=counts.index.str.title(), orientation="h", text=labels,
        color=counts.index, color_discrete_map=TOPIC_COLORS,
        labels={"x": "Articles", "y": "Topic", "color": "Topic"},
    )
    return style_chart(fig, "Articles per topic", "Number of articles")


def words_chart(df):
    """Horizontal bars of the 10 most used words (same stop words as the weekly email)."""
    words = pd.DataFrame(top_words(df, n=10), columns=["word", "count"]).sort_values("count")
    fig = px.bar(
        words, x="count", y="word", orientation="h", text="count",
        color_discrete_sequence=[ACCENT], labels={"count": "Times used", "word": "Word"},
    )
    return style_chart(fig, "Top 10 words", "Times used")


def daily_chart(df, start, end):
    """Stacked bars: one bar per day, split into topic colours."""
    per_day = (
        explode_topics(df)
        .assign(day=lambda d: pd.to_datetime(d["published"].dt.date))
        .groupby(["day", "topic"]).size().reset_index(name="articles")
    )
    fig = px.bar(
        per_day, x="day", y="articles", color="topic", color_discrete_map=TOPIC_COLORS,
        labels={"day": "Day", "articles": "Articles", "topic": "Topic"},
    )
    half_day = pd.Timedelta(hours=12)
    fig.update_xaxes(
        dtick="D1", tickformat="%a %d %b",
        range=[pd.Timestamp(start) - half_day, pd.Timestamp(end) + half_day],
    )
    return style_chart(fig, "Articles per day, by topic", None, "Number of articles", legend=True)


def hour_chart(df):
    """Bars of articles per hour of the day (Kigali), with our collection times marked."""
    hours = df["published"].dt.hour.value_counts().reindex(range(24), fill_value=0)
    fig = px.bar(
        x=[f"{hour:02d}:00" for hour in hours.index], y=hours.values,
        color_discrete_sequence=[ACCENT], labels={"x": "Hour", "y": "Articles"},
    )
    for hour in (7, 19):  # x positions on a category axis are 0, 1, 2, ...
        fig.add_vline(x=hour, line_dash="dot", line_color="#F2A900",
                      annotation_text="collect", annotation_position="top")
    return style_chart(fig, "What time articles are published (Kigali)", "Hour of the day", "Number of articles")


def site_chart(df):
    """Horizontal bars of articles per news site."""
    counts = df["site"].value_counts().sort_values()
    fig = px.bar(
        x=counts.values, y=counts.index, orientation="h", text=counts.values,
        color=counts.index, color_discrete_sequence=SITE_COLORS,
        labels={"x": "Articles", "y": "News site", "color": "News site"},
    )
    return style_chart(fig, "Articles per news site", "Number of articles")


def section_chart(df):
    """Horizontal bars of the 10 most common sections, or None if no site gives one."""
    counts = df["section"].dropna().value_counts().head(10).sort_values()
    if counts.empty:
        return None
    fig = px.bar(
        x=counts.values, y=counts.index, orientation="h", text=counts.values,
        color_discrete_sequence=[ACCENT], labels={"x": "Articles", "y": "Section"},
    )
    return style_chart(fig, "Top sections (as named by the sites)", "Number of articles")


def topic_site_heatmap(df):
    """Table of colours: topics down, sites across, darker = more articles."""
    per_topic = explode_topics(df)
    table = pd.crosstab(per_topic["topic"].str.title(), per_topic["site"])
    fig = px.imshow(
        table, text_auto=True, aspect="auto", color_continuous_scale="Blues",
        labels={"x": "News site", "y": "Topic", "color": "Articles"},
    )
    fig.update_coloraxes(showscale=False)
    return style_chart(fig, "Which site covers which topic", "News site", None)


def show_chart(place, fig, how_to_read):
    """Draw one chart in a bordered card, with a one-line 'how to read it' under it."""
    with place.container(border=True):
        if fig is None:
            st.info("The sites give no data for this chart in the selected period.")
        else:
            st.plotly_chart(fig, width="stretch", config=CHART_CONFIG)
        st.caption(how_to_read)


def show_key_findings(period):
    """A few sentences that say what the charts show, in plain words."""
    stories = unique_stories(period)
    total = len(stories)
    counts = topic_counts(stories)
    days = stories["published"].dt.date.value_counts()
    sites = period["site"].value_counts()
    words = ", ".join(word for word, _ in top_words(stories, n=3))
    repeats = len(period) - total
    findings = [
        f"**{counts.index[0].title()}** was the most covered topic: "
        f"{counts.iloc[0]} of {total} stories ({counts.iloc[0] / total:.0%}).",
        f"The busiest day was **{days.index[0]:%A %d %B}** with {days.iloc[0]} stories.",
        f"**{sites.index[0]}** published the most: {sites.iloc[0]} of {len(period)} articles.",
        f"The most used words were **{words}**.",
    ]
    if repeats:
        findings.append(f"**{repeats}** article(s) told a story another site had already published; each story is counted once.")
    with st.container(border=True):
        st.markdown("#### 🔎 Key findings")
        st.markdown("\n".join(f"- {finding}" for finding in findings))


def show_overview(period, chosen, start, end):
    """The Overview tab: KPI cards, key findings and charts grouped by question.

    Charts about topics and words use unique stories; charts about sites use all articles.
    """
    show_kpis(period, chosen)
    if period.empty:
        st.info("No articles match these filters. Try a wider date range, another topic, or clear the search.")
        return
    stories = unique_stories(period)
    show_key_findings(period)

    st.subheader("What is the news about?")
    row = st.columns(2)
    show_chart(row[0], topic_chart(stories),
               "Longer bar = more stories. A story told by two sites counts once; "
               "one story can have several topics, so the shares add up to more than 100%.")
    show_chart(row[1], words_chart(stories),
               "Words used most in headlines and summaries (English and Kinyarwanda), "
               "without common words like 'the', 'kandi' or 'Rwanda'.")

    st.subheader("When is it published?")
    row = st.columns(2)
    show_chart(row[0], daily_chart(stories, start, end),
               "Bar height = stories that day; colours show the topics. A story with two topics counts in both.")
    show_chart(row[1], hour_chart(period),
               "Dotted lines are our collection times (07:00 and 19:00). Each feed lists only its latest ~10 articles.")

    st.subheader("Who publishes it?")
    row = st.columns(2)
    show_chart(row[0], site_chart(period), "Number of articles each news site published in this period.")
    show_chart(row[1], section_chart(period), "The section the site itself put the article in (e.g. Business, Regional).")
    show_chart(st, topic_site_heatmap(period),
               "Read across a row to compare sites on one topic. Darker blue = more articles.")


def show_explorer(period):
    """The Explore tab: a searchable table, a CSV download and headlines by topic."""
    if period.empty:
        st.info("No articles match these filters.")
        return
    st.caption(f"{len(period)} articles, newest first. Click a column name to sort.")
    st.dataframe(
        period[["published", "site", "section", "headline", "summary", "topics", "author", "link", "same_story_as"]],
        hide_index=True, width="stretch",
        column_config={
            "published": st.column_config.DatetimeColumn("Published (Kigali)", format="D MMM YYYY, HH:mm"),
            "site": "Site",
            "section": "Section",
            "headline": st.column_config.TextColumn("Headline", width="large"),
            "summary": st.column_config.TextColumn("Summary (max 2 sentences)", width="large"),
            "topics": st.column_config.ListColumn("Topics"),
            "author": "Author",
            "link": st.column_config.LinkColumn("Link", display_text="Open ↗"),
            "same_story_as": st.column_config.LinkColumn(
                "Same story as", display_text="First telling ↗",
                help="Filled in when another site published this story first.",
            ),
        },
    )
    csv = period.assign(topics=period["topics"].apply(";".join)).to_csv(index=False)
    st.download_button(
        "⬇ Download these articles (CSV)", csv.encode("utf-8-sig"),
        file_name="headlines_filtered.csv", mime="text/csv",
    )

    st.subheader("Headlines by topic")
    stories = unique_stories(period)
    also = other_sites(period)
    for topic, count in topic_counts(stories).items():
        with st.expander(f"{topic.title()} · {count} stor{'ies' if count != 1 else 'y'}"):
            for row in articles_for_topic(stories, topic).itertuples():
                st.markdown(f"**[{escape_markdown(row.headline)}]({row.link})**  \n{escape_markdown(row.summary)}")
                also_text = f" · also in {', '.join(also[row.link])}" if row.link in also else ""
                st.caption(f"{row.site} · {row.published:%a %d %b, %H:%M}{also_text}")


def show_email_preview(period, start, end):
    """The email tab: the email exactly as send_email.py builds it, for these articles."""
    start_time = datetime.combine(start, time.min, tzinfo=KIGALI)
    end_time = datetime.combine(end, time.max, tzinfo=KIGALI)
    st.caption(
        "Built by the same functions that send_email.py uses, for the articles selected "
        "on the left. With the default filters it covers the same week as the Monday email."
    )
    with st.container(border=True):
        st.markdown(f"**Subject:** {escape_markdown(build_subject(period, start_time, end_time))}")
        st.caption("From: GMAIL_ADDRESS · To: REPORT_RECIPIENT (both set in .env or GitHub Secrets)")
        st.html(build_email_html(period, start_time, end_time))
    with st.expander("Plain-text version (shown by email apps that cannot display HTML)"):
        st.code(build_email_body(period, start_time, end_time), language=None, wrap_lines=True)


def main():
    """Load the data, read the filters and draw the three tabs."""
    st.markdown(CSS, unsafe_allow_html=True)
    if not PARQUET_PATH.exists():
        st.info("No data yet. Run `python src/collect.py` first, then refresh this page.")
        st.stop()
    df = load_data(str(PARQUET_PATH), PARQUET_PATH.stat().st_mtime)
    if df.empty:
        st.info("The data file is empty. Run `python src/collect.py` first, then refresh this page.")
        st.stop()

    start, end, sites, topics, keyword = sidebar_filters(df)
    chosen = filter_choices(df, sites, topics, keyword)
    period = filter_dates(chosen, start, end)

    show_header(df)
    overview, explore, email = st.tabs(["Overview", "Explore", "Weekly email preview"])
    with overview:
        show_overview(period, chosen, start, end)
    with explore:
        show_explorer(period)
    with email:
        show_email_preview(period, start, end)


main()
