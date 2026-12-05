"""Shared time-series and counting helpers."""
from __future__ import annotations

import re
from collections import Counter

import pandas as pd

from ..dates import to_local

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def filter_period(df: pd.DataFrame, col: str, start, end) -> pd.DataFrame:
    """Rows whose ``col`` falls in [start, end]. ``None`` bounds mean open-ended."""
    if df.empty or col not in df.columns:
        return df
    d = pd.to_datetime(df[col], errors="coerce")
    mask = d.notna()
    if start is not None:
        mask &= d >= pd.Timestamp(start)
    if end is not None:
        mask &= d < pd.Timestamp(end) + pd.Timedelta(days=1)
    return df[mask]


def counts_by_period(dates: pd.Series, freq: str = "MS") -> pd.DataFrame:
    """Number of events per period. freq: D, W-MON, MS (month), QS, YS."""
    d = pd.to_datetime(pd.Series(dates), errors="coerce").dropna()
    if d.empty:
        return pd.DataFrame({"period": pd.Series(dtype="datetime64[ns]"), "count": pd.Series(dtype="int64")})
    out = d.to_frame("d").set_index("d").resample(freq).size().rename("count").reset_index()
    return out.rename(columns={"d": "period"})


def cumulative(dates: pd.Series, freq: str = "MS") -> pd.DataFrame:
    """Events per period plus a running total."""
    out = counts_by_period(dates, freq)
    out["total"] = out["count"].cumsum()
    return out


def weekday_hour(dates: pd.Series, tz: str) -> pd.DataFrame:
    """7 x 24 matrix (rows Monday..Sunday) of event counts in local time."""
    d = to_local(pd.Series(dates).dropna(), tz)
    grid = pd.DataFrame(0, index=DAYS, columns=range(24))
    if d.empty:
        return grid
    t = pd.crosstab(d.dt.day_name(), d.dt.hour)
    return grid.add(t.reindex(index=DAYS, columns=range(24)).fillna(0), fill_value=0).astype(int)


def by_weekday(dates: pd.Series, tz: str) -> pd.DataFrame:
    """Event counts per weekday (local time)."""
    d = to_local(pd.Series(dates).dropna(), tz)
    s = d.dt.day_name().value_counts().reindex(DAYS, fill_value=0)
    return s.rename_axis("weekday").reset_index(name="count")


def by_hour(dates: pd.Series, tz: str) -> pd.DataFrame:
    """Event counts per hour of day (local time)."""
    d = to_local(pd.Series(dates).dropna(), tz)
    s = d.dt.hour.value_counts().reindex(range(24), fill_value=0)
    return s.rename_axis("hour").reset_index(name="count")


def top_counts(values: pd.Series, n: int = 10, label: str = "value") -> pd.DataFrame:
    """The ``n`` most frequent non-empty values."""
    v = pd.Series(values).dropna().astype(str).str.strip()
    v = v[v != ""]
    if v.empty:
        return pd.DataFrame({label: pd.Series(dtype="string"), "count": pd.Series(dtype="int64")})
    return v.value_counts().head(n).rename_axis(label).reset_index(name="count")


def explode_list(values: pd.Series, sep: str = ";") -> pd.Series:
    """'a; b; c' cells -> one value per row."""
    v = pd.Series(values).dropna().astype(str)
    out = v.str.split(sep).explode().str.strip()
    return out[out != ""].reset_index(drop=True)


def active_days(dates: pd.Series) -> pd.Series:
    """Sorted unique calendar days that have at least one event."""
    d = pd.to_datetime(pd.Series(dates), errors="coerce").dropna().dt.normalize()
    return pd.Series(sorted(d.unique()))


def streaks(dates: pd.Series, today=None) -> dict:
    """Longest run of consecutive active days, and the current run ending today/yesterday."""
    days = active_days(dates)
    if days.empty:
        return {"longest": 0, "current": 0, "active_days": 0}
    diffs = days.diff().dt.days.fillna(1).ne(1).cumsum()
    runs = days.groupby(diffs).size()
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    current = 0
    if (today - days.iloc[-1]).days <= 1:
        current = int(runs.iloc[-1])
    return {"longest": int(runs.max()), "current": current, "active_days": int(len(days))}


_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#.\-]{1,}")


def top_words(texts: pd.Series, n: int = 20, stopwords=()) -> pd.DataFrame:
    """Most frequent words in a text column, ignoring ``stopwords``."""
    stop = {s.lower() for s in stopwords}
    c = Counter()
    for t in pd.Series(texts).dropna().astype(str):
        for w in _WORD.findall(t.lower()):
            w = w.strip(".-")
            if len(w) > 1 and w not in stop:
                c[w] += 1
    return pd.DataFrame(c.most_common(n), columns=["word", "count"])


def pct(part, whole) -> float | None:
    """Percentage ``part / whole`` rounded to 1 decimal (None when ``whole`` is 0)."""
    try:
        return None if not whole else round(float(part) / float(whole) * 100, 1)
    except (TypeError, ValueError):
        return None
