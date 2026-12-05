"""Merge repeated / overlapping exports without duplicates.

LinkedIn uses the same file names in every export and export periods overlap.
Rules (per dataset, declared in ``lpa.schema``):

* ``snapshot`` datasets (profile, skills, positions, ...) describe your
  *current* state -> the **newest export wins**.
* ``history`` datasets (messages, reactions, searches, ...) -> **all exports are
  combined** and duplicate records removed using the dataset's ``dedupe`` key
  columns. Keys are normalized first: dates are compared to the minute (so
  different date formats still match) and text is case/space-insensitive.
  When duplicates are found the newest export's version is kept.
* ``connections`` is special: the newest export decides *who* you are connected
  to; Company / Position / Email left blank by a newer export are filled from
  older exports of the same person (matched by profile URL, else name).
"""
from __future__ import annotations

import re
from datetime import datetime

import pandas as pd

from .conform import empty_frame
from .schema import Dataset


def export_date(name: str, fallback: datetime) -> pd.Timestamp:
    """Export date from LinkedIn's archive name (…_12-04-2026.zip), else ``fallback``."""
    for pattern, fmt in ((r"(\d{4}-\d{2}-\d{2})", "%Y-%m-%d"), (r"(\d{2}-\d{2}-\d{4})", "%m-%d-%Y")):
        found = re.findall(pattern, str(name))
        if found:
            try:
                return pd.Timestamp(datetime.strptime(found[-1], fmt))
            except ValueError:
                pass
    return pd.Timestamp(fallback)


def normalize_key(series: pd.Series) -> pd.Series:
    """Comparable form of a key column (dates to the minute, text lower-case/trimmed)."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series.dt.floor("min").dt.strftime("%Y-%m-%d %H:%M").fillna("")
    return (series.astype("string").fillna("").str.strip().str.lower()
            .str.replace(r"\s+", " ", regex=True))


def merge_frames(spec: Dataset, frames: list[pd.DataFrame]) -> tuple[pd.DataFrame, str]:
    """Combine several conformed exports of one dataset (``frames`` ordered oldest -> newest)."""
    frames = [f for f in frames if f is not None]
    if not frames:
        return empty_frame(spec), "no data"
    if spec.key == "connections":
        return merge_connections(frames)
    if spec.merge != "history" or len(frames) == 1:
        how = "newest export" if len(frames) > 1 else "single export"
        return frames[-1].reset_index(drop=True), how
    allf = pd.concat(frames, ignore_index=True)
    keys = [k for k in spec.dedupe if k in allf.columns] or list(allf.columns)
    norm = pd.DataFrame({k: normalize_key(allf[k]) for k in keys})
    return allf[~norm.duplicated(keep="last")].reset_index(drop=True), "combined, de-duplicated"


def merge_connections(frames: list[pd.DataFrame]) -> tuple[pd.DataFrame, str]:
    """Newest export decides who is connected; blanks are filled from older exports."""
    latest = frames[-1].copy()
    if len(frames) == 1:
        return latest.reset_index(drop=True), "single export"
    key = "url" if latest["url"].notna().any() else None
    if key is None:  # fall back to full name
        for f in frames:
            f["_name_key"] = (f["first_name"].fillna("") + " " + f["last_name"].fillna("")).str.strip().str.lower()
        latest["_name_key"] = (latest["first_name"].fillna("") + " " + latest["last_name"].fillna("")).str.strip().str.lower()
        key = "_name_key"
    filled = 0
    for older in reversed(frames[:-1]):
        o = older[older[key].notna()].drop_duplicates(key, keep="last").set_index(key)
        for c in ("company", "position", "email_address"):
            if c not in o.columns or c not in latest.columns:
                continue
            blank = latest[c].isna() | (latest[c].astype("string").str.strip() == "")
            fill = latest.loc[blank, key].map(o[c])
            fill = fill[fill.notna() & (fill.astype("string").str.strip() != "")]
            latest.loc[fill.index, c] = fill
            if c == "company":
                filled += len(fill)
    latest = latest.drop(columns=["_name_key"], errors="ignore").reset_index(drop=True)
    return latest, "newest export" + (f", {filled} companies filled from older exports" if filled else "")
