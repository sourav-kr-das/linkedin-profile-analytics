"""Content performance from the analytics Excel export (impressions, followers, audience)."""
from __future__ import annotations

import pandas as pd


def period_totals(daily: pd.DataFrame, start=None, end=None) -> dict:
    """Impressions, engagements and engagement rate for a date range."""
    d = daily.dropna(subset=["date"])
    if start is not None:
        d = d[d["date"] >= pd.Timestamp(start)]
    if end is not None:
        d = d[d["date"] < pd.Timestamp(end) + pd.Timedelta(days=1)]
    imp, eng = d["impressions"].sum(min_count=1), d["engagements"].sum(min_count=1)
    return {"days": int(len(d)), "impressions": None if pd.isna(imp) else float(imp),
            "engagements": None if pd.isna(eng) else float(eng),
            "engagement_rate": round(float(eng) / float(imp) * 100, 2) if not pd.isna(imp) and imp and not pd.isna(eng) else None}


def weekly(daily: pd.DataFrame) -> pd.DataFrame:
    """Weekly impressions, engagements and engagement rate."""
    d = daily.dropna(subset=["date"]).set_index("date")[["impressions", "engagements"]]
    if d.empty:
        return pd.DataFrame(columns=["date", "impressions", "engagements", "engagement_rate"])
    w = d.resample("W-MON", label="left").sum(min_count=1).reset_index()
    w["engagement_rate"] = (w["engagements"] / w["impressions"].where(w["impressions"] > 0) * 100).round(2)
    return w


def posts_ranked(posts: pd.DataFrame) -> pd.DataFrame:
    """Posts sorted by impressions with their engagement rate."""
    p = posts.copy()
    p["engagement_rate"] = (p["engagements"] / p["impressions"].where(p["impressions"] > 0) * 100).round(2)
    return p.sort_values("impressions", ascending=False, na_position="last").reset_index(drop=True)
