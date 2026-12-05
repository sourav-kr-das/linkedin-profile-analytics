"""Your activity on LinkedIn: posts, comments, reactions, reposts, votes, saves, searches, media."""
from __future__ import annotations

import re

import pandas as pd

from .common import top_words

# dataset key -> (label, date column)
ACTIVITY_SOURCES = {
    "shares": ("Posts", "date"),
    "comments": ("Comments", "date"),
    "reactions": ("Reactions", "date"),
    "reposts": ("Reposts", "date"),
    "votes": ("Poll votes", "date"),
    "saved_items": ("Saved posts", "created_time"),
    "rich_media": ("Media uploads", "date_time"),
}
CREATE = {"Posts", "Comments", "Reposts", "Media uploads"}     # you produced content
CONSUME = {"Reactions", "Poll votes", "Saved posts"}           # you engaged with others' content


def activity_long(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """All activities as rows (date, type)."""
    parts = []
    for key, (label, col) in ACTIVITY_SOURCES.items():
        df = frames.get(key)
        if df is not None and col in df.columns and not df.empty:
            d = pd.to_datetime(df[col], errors="coerce").dropna()
            parts.append(pd.DataFrame({"date": d.values, "type": label}))
    if not parts:
        return pd.DataFrame({"date": pd.Series(dtype="datetime64[ns]"), "type": pd.Series(dtype="string")})
    return pd.concat(parts, ignore_index=True).sort_values("date").reset_index(drop=True)


def creator_ratio(act: pd.DataFrame) -> dict:
    """How much you create vs. react. Creator share = created / (created + engaged)."""
    created = int(act["type"].isin(CREATE).sum())
    engaged = int(act["type"].isin(CONSUME).sum())
    total = created + engaged
    return {"created": created, "engaged": engaged,
            "creator_share": round(created / total * 100, 1) if total else None}


def daily_calendar(act: pd.DataFrame, days: int = 371, today=None) -> pd.DataFrame:
    """Daily activity counts for a GitHub-style heatmap (weeks x weekdays)."""
    end = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    start = end - pd.Timedelta(days=days - 1)
    idx = pd.date_range(start, end, freq="D")
    d = pd.to_datetime(act["date"], errors="coerce").dt.normalize()
    counts = d[(d >= start) & (d <= end)].value_counts().reindex(idx, fill_value=0)
    out = counts.rename_axis("day").reset_index(name="count")
    out["weekday"] = out["day"].dt.weekday
    out["week"] = ((out["day"] - start).dt.days + start.weekday()) // 7
    return out


HASHTAG = re.compile(r"(?:hashtag#|#)([A-Za-z][A-Za-z0-9_]+)")


def post_stats(shares: pd.DataFrame) -> pd.DataFrame:
    """Per-post features: length, words, hashtags, has link / media."""
    text = shares["share_commentary"].fillna("").astype(str)
    out = pd.DataFrame({"date": shares["date"], "text": text, "link": shares["share_link"]})
    out["characters"] = text.str.len()
    out["words"] = text.str.split().str.len().fillna(0).astype(int)
    out["hashtags"] = text.apply(lambda t: len(HASHTAG.findall(t)))
    out["has_link"] = shares["shared_url"].fillna("").str.strip().ne("")
    out["has_media"] = shares["media_url"].fillna("").str.strip().ne("")
    return out


def top_hashtags(shares: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    """Most used hashtags across your posts."""
    tags = shares["share_commentary"].fillna("").astype(str).apply(lambda t: [h.lower() for h in HASHTAG.findall(t)])
    s = tags.explode().dropna()
    if s.empty:
        return pd.DataFrame({"hashtag": pd.Series(dtype="string"), "posts": pd.Series(dtype="int64")})
    return s.value_counts().head(n).rename_axis("hashtag").reset_index(name="posts")


SEARCH_CATEGORIES = [
    ("Jobs & hiring", r"\b(job|jobs|hiring|vacanc|opening|walk ?in|recruit|career|intern)"),
    ("Data & cloud tech", r"\b(snowflake|sql|python|spark|pyspark|aws|azure|gcp|dbt|airflow|databricks|data|etl|kafka|cloud|ai|ml|llm)"),
    ("Companies", r"\b(ltd|limited|inc|technologies|solutions|consult|services|pvt)\b"),
]


def search_category(q: str) -> str:
    """Theme of one search query (jobs, data/cloud tech, companies, people/other)."""
    for label, pat in SEARCH_CATEGORIES:
        if re.search(pat, q, re.I):
            return label
    return "People & other"


def search_stats(searches: pd.DataFrame, stopwords=()) -> dict:
    """Totals, top queries, top words and themes of your LinkedIn searches."""
    q = searches["search_query"].fillna("").astype(str).str.strip()
    q = q[q != ""]
    norm = q.str.lower()
    return {
        "total": int(len(q)), "unique": int(norm.nunique()),
        "top_queries": norm.value_counts().head(20).rename_axis("query").reset_index(name="times"),
        "top_words": top_words(q, 25, stopwords),
        "categories": norm.apply(search_category).value_counts().rename_axis("category").reset_index(name="searches"),
    }


def comment_stats(comments: pd.DataFrame) -> dict:
    """Number of comments and their average length in words."""
    t = comments["message"].fillna("").astype(str)
    return {"count": int(len(comments)), "avg_words": round(float(t.str.split().str.len().mean()), 1) if len(t) else None}


def media_types(media: pd.DataFrame) -> pd.DataFrame:
    """'You uploaded a feed photo on ...' -> 'feed photo'."""
    raw = media.get("date_time_raw")
    src = media["media_description"] if raw is None else raw
    kind = media.get("media_link", pd.Series(dtype="string")).fillna("").str.extract(r"/(image|video|document)", expand=False)
    return kind.fillna("other").value_counts().rename_axis("type").reset_index(name="uploads")
