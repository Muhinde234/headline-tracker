"""Streamlit dashboard for the Rwanda news headlines tracker.

Run:  streamlit run src/app.py
It only reads outputs/headlines.parquet; it never contacts the news sites.
"""
import re
from datetime import datetime, time, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from collect import KIGALI, PARQUET_PATH, TOPICS
from documentation import slide_label, slides_markdown, with_live_numbers
from send_email import (
    ACCENT, TOPIC_COLORS, articles_for_topic, build_email_body, build_email_html,
    build_subject, other_sites, top_words, topic_counts, unique_stories,
)

st.set_page_config(page_title="Rwanda Headlines Tracker", page_icon=":material/newspaper:", layout="wide")

ROOT = Path(__file__).resolve().parent.parent
DOC_PAGES = {  # the project's written documentation, shown by the Documentation button
    "Project overview": ROOT / "README.md",
    "How the code works": ROOT / "docs" / "how-it-works.md",
    "Methodology and decisions": ROOT / "docs" / "methodology.md",
}
SITE_COLORS = ["#0B6E99", "#F2A900", "#2E7D32", "#6A1B9A"]
CHART_HEIGHT = 360
CHART_CONFIG = {"displayModeBar": False}  # hide Plotly's toolbar for a cleaner look
NO_MATCH_MESSAGE = (
    "No articles match **all** your filters together (dates, site, topic and search). "
    "Remove one of them, for example clear the search box or the topic."
)

# Line icons from Lucide (https://lucide.dev, ISC licence): the inside of each 24 x 24 SVG.
LUCIDE = {
    "newspaper": '<path d="M15 18h-5"/><path d="M18 14h-8"/><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-4 0v-9a2 2 0 0 1 2-2h2"/><rect width="8" height="4" x="10" y="6" rx="1"/>',
    "refresh": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
    "lightbulb": '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/><circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    "list": '<path d="M3 12h.01"/><path d="M3 18h.01"/><path d="M3 6h.01"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M8 6h13"/>',
    "mail": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
}

CSS = """
<style>
.block-container {padding-top: 2rem;}
.hero {border-left: 6px solid #0B6E99; padding: 0.3rem 0 0.3rem 1rem; margin-bottom: 1.2rem;}
.hero-title {display: flex; align-items: center; gap: 0.6rem;
             font-size: 2rem; font-weight: 700; color: #1F2933;}
.hero-subtitle {color: #5F6B7A; margin: 0.2rem 0 0.5rem;}
.pill {display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.15rem 0.75rem;
       border-radius: 999px; background: #E6F1F7; color: #0B6E99; font-size: 0.85rem;}
.section-title {display: flex; align-items: center; gap: 0.5rem; margin: 1.6rem 0 0.8rem;
                font-size: 1.35rem; font-weight: 700; color: #1F2933;}
.section-title.small {font-size: 1.15rem; margin-top: 0.2rem;}
.slide-title {display: flex; align-items: center; gap: 0.7rem; margin: 0.3rem 0 0.6rem;
              font-size: 1.5rem; font-weight: 700; color: #1F2933;}
.slide-number {display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
               width: 2rem; height: 2rem; border-radius: 999px; background: #0B6E99;
               color: white; font-size: 0.95rem; font-weight: 700;}
</style>
"""


def icon(name, size=22, color=ACCENT):
    """A Lucide line icon as inline SVG, in the given size and colour."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'style="color:{color};flex-shrink:0">{LUCIDE[name]}</svg>'
    )


def section_title(text, icon_name, small=False):
    """A section heading with a Lucide icon in front of it."""
    css_class = "section-title small" if small else "section-title"
    st.markdown(f'<div class="{css_class}">{icon(icon_name)}{text}</div>', unsafe_allow_html=True)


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
    keyword = st.sidebar.text_input(
        "Search", placeholder="e.g. bank, Burundi, music",
        help="Looks in the headline, summary, topics, section, site and author. Not case-sensitive.",
    )
    return start, end, sites, topics, keyword.strip()


def sidebar_footer(df, period):
    """Under the filters: how many articles they keep, and where the data comes from."""
    st.sidebar.markdown(f"**Showing {len(period)} of {len(df)} articles**")
    st.sidebar.divider()
    st.sidebar.caption(
        f"Sources: {', '.join(sorted(df['site'].unique()))} (RSS feeds). "
        "Only the headline, a short summary and the link are stored."
    )


def filter_choices(df, sites, topics, keyword):
    """Keep the articles from the chosen sites and topics that contain the keyword."""
    keep = pd.Series(True, index=df.index)
    if sites:
        keep &= df["site"].isin(sites)
    if topics:
        keep &= df["topics"].apply(matches_topics, chosen=topics)
    if keyword:
        searchable = (
            df["headline"].fillna("") + " " + df["summary"].fillna("") + " "
            + df["topics"].apply(" ".join) + " " + df["section"].fillna("") + " "
            + df["site"].fillna("") + " " + df["author"].fillna("")
        )
        keep &= searchable.str.contains(keyword, case=False, regex=False)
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
<div class="hero-title">{icon("newspaper", size=34)}Rwanda News Headlines Tracker</div>
<div class="hero-subtitle">What Rwandan news sites are talking about, collected twice a day from their RSS feeds.</div>
<span class="pill">{icon("refresh", size=14)}Last updated: {latest:%a %d %b %Y, %H:%M} Kigali time</span>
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
    top_topic = counts.index[0].title() if len(counts) else "–"
    top_count = f"{counts.iloc[0]} stories" if len(counts) else None

    cards = st.columns(4)
    cards[0].metric(
        "Articles in range", len(period), border=True,
        help=f"{len(stories)} different stories: a story told by several sites counts once.",
    )
    cards[1].metric("News sources", period["site"].nunique(), border=True)
    cards[2].metric("Top topic", top_topic, delta=top_count, delta_color="off", delta_arrow="off", border=True)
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
    fig.update_traces(selector=dict(type="bar"), textangle=0, textposition="outside", cliponaxis=False)
    # Leave room on the right of horizontal bars, so the labels next to them are not cut off.
    widths = [value for trace in fig.data if trace.type == "bar" and trace.orientation == "h" for value in trace.x]
    if widths:
        fig.update_xaxes(range=[0, max(widths) * 1.25])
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
    return style_chart(fig, "Stories per topic", "Number of stories")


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
        articles = "article" if repeats == 1 else "articles"
        findings.append(f"**{repeats}** {articles} told a story another site had already published; each story is counted once.")
    with st.container(border=True):
        section_title("Key findings", "lightbulb", small=True)
        st.markdown("\n".join(f"- {finding}" for finding in findings))


def show_overview(period, chosen, start, end):
    """The Overview tab: KPI cards, key findings and charts grouped by question.

    Charts about topics and words use unique stories; charts about sites use all articles.
    """
    show_kpis(period, chosen)
    if period.empty:
        st.info(NO_MATCH_MESSAGE, icon=":material/filter_alt_off:")
        return
    stories = unique_stories(period)
    show_key_findings(period)

    section_title("What is the news about?", "tag")
    row = st.columns(2)
    show_chart(row[0], topic_chart(stories),
               "Longer bar = more stories. A story told by two sites counts once; "
               "one story can have several topics, so the shares add up to more than 100%.")
    show_chart(row[1], words_chart(stories),
               "Words used most in headlines and summaries (English and Kinyarwanda), "
               "without common words like 'the', 'kandi' or 'Rwanda'.")

    section_title("When is it published?", "clock")
    row = st.columns(2)
    show_chart(row[0], daily_chart(stories, start, end),
               "Bar height = stories that day; colours show the topics. A story with two topics counts in both.")
    show_chart(row[1], hour_chart(period),
               "Dotted lines are our collection times (07:00 and 19:00). Each feed lists only its latest ~10 articles.")

    section_title("Who publishes it?", "globe")
    row = st.columns(2)
    show_chart(row[0], site_chart(period), "Number of articles each news site published in this period.")
    show_chart(row[1], section_chart(period), "The section the site itself put the article in (e.g. Business, Regional).")
    show_chart(st, topic_site_heatmap(period),
               "Read across a row to compare sites on one topic. Darker blue = more articles.")


def show_explorer(period):
    """The Explore tab: a searchable table, a CSV download and headlines by topic."""
    if period.empty:
        st.info(NO_MATCH_MESSAGE, icon=":material/filter_alt_off:")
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
        "Download these articles (CSV)", csv.encode("utf-8-sig"), icon=":material/download:",
        file_name="headlines_filtered.csv", mime="text/csv",
    )

    section_title("Headlines by topic", "list")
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


def live_numbers(df):
    """Markdown about all the data collected so far (ignores the filters)."""
    stories = unique_stories(df)
    counts = topic_counts(stories)
    words = ", ".join(word for word, _ in top_words(stories, n=5))
    sites = ", ".join(f"{site} ({count})" for site, count in df["site"].value_counts().items())
    return (
        f"- **{len(df)} articles** collected between {df['published'].min():%d %b %Y} "
        f"and {df['published'].max():%d %b %Y}.\n"
        f"- **{len(stories)} different stories** ({len(df) - len(stories)} told by more than one site).\n"
        f"- Per site: {sites}.\n"
        f"- Most covered topic: **{counts.index[0].title()}** ({counts.iloc[0]} stories).\n"
        f"- Most used words: **{words}**.\n\n"
        f"*Numbers as of {datetime.now(KIGALI):%d %b %Y, %H:%M} Kigali time.*"
    )


def show_slide(number, total, slide):
    """One slide: a numbered title, an optional diagram and the Markdown body, in a card."""
    with st.container(border=True):
        label = slide_label(slide)
        st.caption(f"Slide {number} of {total}" + (f" · {label}" if label else ""))
        st.markdown(
            f'<div class="slide-title"><span class="slide-number">{number}</span>{slide["title"]}</div>',
            unsafe_allow_html=True,
        )
        if "diagram" in slide:
            st.graphviz_chart(slide["diagram"], width="stretch")
        st.markdown(slide["body"])


def go_to_slide(index):
    """Button callback: remember which slide to show."""
    st.session_state.slide = index


def set_view(view):
    """Button callback: switch between the dashboard and the slides."""
    st.session_state.view = view


def slides_sidebar(slides, numbers):
    """Sidebar for the slides: one button per slide, grouped by section, and the download."""
    current = st.session_state.slide
    section = None
    for index, slide in enumerate(slides):
        if slide.get("section") != section:
            section = slide.get("section")
            st.sidebar.markdown(f"**{slide_label(slide)}**")
        st.sidebar.button(
            f"{index + 1}. {slide['title']}", key=f"go_{index}", width="stretch",
            type="primary" if index == current else "tertiary",
            on_click=go_to_slide, args=(index,),
        )
    st.sidebar.divider()
    st.sidebar.download_button(
        "Download slides (Markdown)", slides_markdown(numbers).encode("utf-8"),
        icon=":material/download:", file_name="slides.md", mime="text/markdown", width="stretch",
    )
    st.sidebar.button("Back to dashboard", icon=":material/dashboard:", width="stretch",
                      on_click=set_view, args=("dashboard",))


def show_slides(df):
    """The project presentation, one slide at a time."""
    numbers = live_numbers(df)
    slides = with_live_numbers(numbers)
    st.session_state.setdefault("slide", 0)
    st.session_state.slide = min(st.session_state.slide, len(slides) - 1)
    slides_sidebar(slides, numbers)

    current = st.session_state.slide
    show_slide(current + 1, len(slides), slides[current])
    previous, _, following = st.columns([1, 4, 1])
    previous.button("Previous", icon=":material/arrow_back:", width="stretch", disabled=current == 0,
                    on_click=go_to_slide, args=(current - 1,))
    following.button("Next", icon=":material/arrow_forward:", width="stretch",
                     disabled=current == len(slides) - 1, on_click=go_to_slide, args=(current + 1,))


def show_documentation():
    """The project's written documentation (README and docs/), one document at a time."""
    page = st.sidebar.radio("Document", list(DOC_PAGES), key="doc_page")
    st.sidebar.divider()
    st.sidebar.button("Back to dashboard", icon=":material/dashboard:", width="stretch",
                      on_click=set_view, args=("dashboard",))
    text = DOC_PAGES[page].read_text(encoding="utf-8")
    st.markdown(re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL))  # hide notes left for the team


def show_dashboard(df):
    """The Dashboard view: filters in the sidebar and three tabs."""
    start, end, sites, topics, keyword = sidebar_filters(df)
    chosen = filter_choices(df, sites, topics, keyword)
    period = filter_dates(chosen, start, end)
    sidebar_footer(df, period)
    documentation, slides = st.sidebar.columns(2)
    documentation.button("Documentation", icon=":material/menu_book:", width="stretch",
                         on_click=set_view, args=("documentation",))
    slides.button("Slides", icon=":material/slideshow:", width="stretch",
                  on_click=set_view, args=("slides",))

    show_header(df)
    overview, explore, email = st.tabs([
        ":material/dashboard: Overview", ":material/table_view: Explore", ":material/mail: Weekly email preview",
    ])
    with overview:
        show_overview(period, chosen, start, end)
    with explore:
        show_explorer(period)
    with email:
        show_email_preview(period, start, end)


def main():
    """Load the data, then draw the dashboard, the documentation or the slides
    (the last two open from buttons at the bottom of the sidebar)."""
    st.markdown(CSS, unsafe_allow_html=True)
    if not PARQUET_PATH.exists():
        st.info("No data yet. Run `python src/collect.py` first, then refresh this page.")
        st.stop()
    df = load_data(str(PARQUET_PATH), PARQUET_PATH.stat().st_mtime)
    if df.empty:
        st.info("The data file is empty. Run `python src/collect.py` first, then refresh this page.")
        st.stop()

    view = st.session_state.get("view")
    if view == "slides":
        show_slides(df)
    elif view == "documentation":
        show_documentation()
    else:
        show_dashboard(df)


main()
