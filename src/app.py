"""Streamlit dashboard for the Rwanda news headlines tracker.

Run:  streamlit run src/app.py
It only reads outputs/headlines.parquet; it never contacts the news sites.
"""
import pandas as pd
import streamlit as st

from collect import KIGALI, PARQUET_PATH

st.set_page_config(page_title="Rwanda Headlines Tracker", page_icon="📰", layout="wide")


@st.cache_data
def load_data(path, modified_time):
    """Read the Parquet file and make sure 'published' is in Kigali time.

    modified_time is not used inside: it is part of the cache key, so the
    cache is refreshed whenever collect.py rewrites the file.
    """
    df = pd.read_parquet(path)
    df["published"] = pd.to_datetime(df["published"], utc=True).dt.tz_convert(KIGALI)
    df["topics"] = df["topics"].apply(list)
    return df


def main():
    """Load the data, or explain what to do when there is none yet."""
    if not PARQUET_PATH.exists():
        st.info("No data yet. Run `python src/collect.py` first, then refresh this page.")
        st.stop()
    df = load_data(str(PARQUET_PATH), PARQUET_PATH.stat().st_mtime)
    if df.empty:
        st.info("The data file is empty. Run `python src/collect.py` first, then refresh this page.")
        st.stop()

    st.title("Rwanda News Headlines Tracker")
    st.write(
        f"{len(df)} articles loaded, published between "
        f"{df['published'].min():%d %b %Y %H:%M} and "
        f"{df['published'].max():%d %b %Y %H:%M} (Kigali time)."
    )
    st.dataframe(df.head())  # temporary check for Step A, replaced in Step E


main()
