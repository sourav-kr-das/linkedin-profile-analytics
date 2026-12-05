"""Parse every date format found in LinkedIn exports.

Examples seen in real exports (all handled):

=========================================  =========================
'04 Dec 2026'                              Connections
'12/4/26, 5:11 AM'                         Invitations, Job applications (US month/day)
'2026-12-04 13:11:09'                      Reactions, Comments, Shares
'2026-12-04 13:00:39 UTC'                  messages
'2026/07/31 09:23:05 UTC'                  SearchQueries, Ads clicked
'2026/06/10'                               LAN Ads Engagement
'Thu Jan 09 13:09:07 UTC 2025'             Logins, Security challenges
'Wed Nov 18 06:08:20 GMT 2026'             Company follows
'08/21/26 10:33 AM UTC'                    Receipts
'2023-10-02 10:16 UTC'                     Learning
'Nov 2026' / '2018'                        Positions, Education
'You uploaded a feed photo on December 4,  Rich media
 2026 at 6:25 AM (GMT)'
'Jul 31, 2023 03:00 PM - Jul 31, ...'      Events (start time is used)
=========================================  =========================

Strategy: clean the text, try a list of explicit formats on the whole column
(fast and unambiguous), then fall back to pandas' flexible parser for any
values still unparsed. Values that cannot be parsed become NaT - never an error.
All results are timezone-naive and treated as UTC (LinkedIn exports use UTC).
"""
from __future__ import annotations

import pandas as pd

# Tried in order; the first format that parses a value wins for that value.
FORMATS = (
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S", "%Y/%m/%d",
    "%m/%d/%y, %I:%M %p", "%m/%d/%y %I:%M %p", "%m/%d/%Y",
    "%d %b %Y", "%b %Y", "%B %d, %Y at %I:%M %p", "%b %d, %Y %I:%M %p",
    "%a %b %d %H:%M:%S %Y", "%Y",
)
_EMPTY = {"", "n/a", "na", "none", "null", "nan", "-", "not available"}


def clean(series: pd.Series) -> pd.Series:
    """Remove the decorations LinkedIn adds around dates."""
    s = series.astype("string").str.strip()
    s = s.where(~s.str.lower().isin(_EMPTY))
    # Rich media: 'You uploaded a ... on December 4, 2026 at 6:25 AM (GMT)'
    s = s.str.extract(r"on ([A-Z][a-z]+ \d{1,2}, \d{4} at \d{1,2}:\d{2} [AP]M)", expand=False).fillna(s)
    # Events: keep the start of a 'start - end' range
    s = s.str.replace(r"^(.+?\d{1,2}:\d{2} [AP]M) - .*$", r"\1", regex=True)
    # Time-zone words: 'UTC', 'GMT', '(GMT)' anywhere
    s = s.str.replace(r"\(?\b(?:UTC|GMT)\b\)?", " ", regex=True)
    return s.str.replace(r"\s+", " ", regex=True).str.strip()


def parse_dates(series: pd.Series) -> pd.Series:
    """Convert a column of LinkedIn date strings to datetime64 (NaT when unknown)."""
    if series is None or len(series) == 0:
        return pd.Series(pd.NaT, index=getattr(series, "index", None), dtype="datetime64[ns]")
    if pd.api.types.is_datetime64_any_dtype(series):
        out = pd.to_datetime(series, errors="coerce")
        return out.dt.tz_localize(None) if out.dt.tz is not None else out
    s = clean(series)
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    todo = s.notna()
    for fmt in FORMATS:
        if not todo.any():
            break
        parsed = pd.to_datetime(s[todo], format=fmt, errors="coerce")
        hit = parsed.notna()
        out.loc[parsed.index[hit]] = parsed[hit]
        todo.loc[parsed.index[hit]] = False
    if todo.any():                                         # last resort: flexible parser
        try:
            rest = pd.to_datetime(s[todo], errors="coerce", format="mixed")
        except Exception:  # noqa: BLE001
            rest = pd.Series([pd.to_datetime(v, errors="coerce") for v in s[todo]], index=s[todo].index)
        if getattr(rest.dt, "tz", None) is not None:
            rest = rest.dt.tz_localize(None)
        out.loc[rest.index] = rest
    return out


def parse_rate(raw: pd.Series, parsed: pd.Series) -> float | None:
    """Share of non-empty raw values that parsed successfully (None if nothing to parse)."""
    present = clean(raw).notna()
    if not present.any():
        return None
    return float(parsed[present].notna().mean())


def to_local(series: pd.Series, tz: str) -> pd.Series:
    """UTC-naive datetimes -> local naive datetimes (used for hour / weekday statistics)."""
    s = pd.to_datetime(series, errors="coerce")
    try:
        return s.dt.tz_localize("UTC").dt.tz_convert(tz).dt.tz_localize(None)
    except Exception:  # noqa: BLE001 - unknown time zone name: fall back to UTC
        return s
