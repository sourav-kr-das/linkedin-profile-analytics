"""Every LinkedIn date format parses; junk becomes NaT instead of raising."""
import pandas as pd
import pytest

from lpa.dates import parse_dates, parse_rate, to_local

CASES = [
    ("04 Dec 2026", "2026-12-04 00:00"), ("12/4/26, 5:11 AM", "2026-12-04 05:11"),
    ("2026-12-04 13:11:09", "2026-12-04 13:11:09"), ("2026-12-04 13:00:39 UTC", "2026-12-04 13:00:39"),
    ("2026/07/31 09:23:05 UTC", "2026-07-31 09:23:05"), ("2026/06/10", "2026-06-10"),
    ("Thu Jan 09 13:09:07 UTC 2025", "2025-01-09 13:09:07"), ("Wed Nov 18 06:08:20 GMT 2026", "2026-11-18 06:08:20"),
    ("08/21/26 10:33 AM UTC", "2026-08-21 10:33"), ("2023-10-02 10:16 UTC", "2023-10-02 10:16"),
    ("Nov 2026", "2026-11-01"), ("2018", "2018-01-01"),
    ("You uploaded a feed photo on December 4, 2026 at 6:25 AM (GMT)", "2026-12-04 06:25"),
    ("Jul 31, 2023 03:00 PM - Jul 31, 2023 04:00 PM", "2023-07-31 15:00"), ("9/20/20, 11:34 AM", "2020-09-20 11:34"),
]


@pytest.mark.parametrize("raw,expected", CASES)
def test_formats(raw, expected):
    assert parse_dates(pd.Series([raw]))[0] == pd.Timestamp(expected)


@pytest.mark.parametrize("raw", ["N/A", "", None, "not a date", "Not Available"])
def test_missing_or_junk_is_nat(raw):
    assert pd.isna(parse_dates(pd.Series([raw]))[0])


def test_empty_series():
    assert parse_dates(pd.Series([], dtype="string")).empty


def test_parse_rate():
    raw = pd.Series(["2026-01-01", "garbage", None])
    assert parse_rate(raw, parse_dates(raw)) == 0.5
    assert parse_rate(pd.Series([None]), parse_dates(pd.Series([None]))) is None


def test_to_local_converts_and_tolerates_bad_zone():
    s = pd.Series(pd.to_datetime(["2026-01-01 00:00"]))
    assert to_local(s, "Asia/Kolkata")[0] == pd.Timestamp("2026-01-01 05:30")
    assert to_local(s, "Not/AZone")[0] == s[0]
