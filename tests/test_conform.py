"""Conforming guarantees every canonical column exists and records every deviation."""
import random

import pandas as pd
import pytest

from lpa import schema
from lpa.conform import conform, empty_frame
from lpa.readers import read_csv_bytes


def _conform(csv: bytes, key: str):
    r = read_csv_bytes(csv)
    return conform(r.frame, schema.get(key), r.headers)


def codes(res):
    return {(i.code, i.column) for i in res.issues}


def test_exact_and_alias_match():
    res = _conform(b"Name,Skill\nSQL,x\n", "skills")
    assert res.mapping["name"] == "Name" and not res.missing


def test_camel_case_headers_match():
    res = _conform(b"Date,ShareLink,ShareCommentary,SharedUrl,MediaUrl,Visibility\n2026-01-01 10:00:00,l,t,,,X\n", "shares")
    assert not res.missing


def test_shortened_header_matches_exactly():
    # LinkedIn dropping "(if viewed)" from the header still maps to the same canonical column
    res = _conform(b"Content Title,Content Last Watched Date\nA,2026-01-01 10:00 UTC\n", "learning")
    assert res.mapping["content_last_watched_date"] == "Content Last Watched Date"


def test_renamed_header_matched_by_prefix():
    res = _conform(b"Content Title (course name),Content Type\nA,Course\n", "learning")
    assert res.mapping["content_title"] == "Content Title (course name)"
    assert ("renamed_column", "content_title") in codes(res)


def test_missing_optional_and_required_columns():
    res = _conform(b"First Name,Company\nAnn,Acme\n", "connections")
    assert ("missing_required_column", "connected_on") in codes(res)
    assert ("missing_column", "position") in codes(res)
    assert set(schema.get("connections").column_names) <= set(res.frame.columns)
    assert res.frame["connected_on"].isna().all() and pd.api.types.is_datetime64_any_dtype(res.frame["connected_on"])


def test_new_columns_kept_and_reported():
    res = _conform(b"Name,Brand New Column\nSQL,1\n", "skills")
    assert "brand_new_column" in res.frame.columns and ("new_columns", "") in codes(res)


def test_dynamic_dataset_extra_columns_are_not_reported():
    res = _conform(b"Member Skills,Some Future Attribute\nA; B,x\n", "ad_targeting")
    assert ("new_columns", "") not in codes(res)


def test_types_coerced():
    res = _conform(b"Transaction Made At,Total Amount\n08/21/26 10:33 AM UTC,\"1,499.50\"\n", "receipts")
    assert res.frame["total_amount"][0] == 1499.5
    assert res.frame["transaction_made_at"][0] == pd.Timestamp("2026-08-21 10:33")


def test_changed_date_format_is_warned():
    res = _conform(b"Date,Type,Link\nsometime soon,LIKE,x\nnot a date,LIKE,y\n", "reactions")
    assert ("date_format_changed", "date") in codes(res)
    assert res.date_parse_rates["date"] == 0.0


def test_empty_file_issues_downgraded_to_info():
    res = _conform(b"No conversations found\n", "assistant_messages")
    assert res.frame.empty and all(i.level == "info" for i in res.issues)


def test_duplicate_headers_do_not_break():
    res = _conform(b"Job Titles,Job Titles,Job Titles\nA,B,C\n", "ad_targeting")
    assert res.frame.loc[0, "job_titles"] == "A"


def test_empty_frame_has_typed_columns():
    f = empty_frame(schema.get("receipts"))
    assert f.empty and pd.api.types.is_float_dtype(f["total_amount"])
    assert pd.api.types.is_datetime64_any_dtype(f["transaction_made_at"])


@pytest.mark.parametrize("seed", range(25))
def test_random_column_loss_never_breaks_and_keeps_schema(sample_files, seed):
    """Property test: drop a random subset of columns from every sample file."""
    rnd = random.Random(seed)
    from lpa.detection import classify_by_name
    for name, raw in sample_files.items():
        key = classify_by_name(name)
        r = read_csv_bytes(raw)
        keep = [c for c in r.headers if rnd.random() > 0.5]
        df = r.frame[keep] if keep else r.frame.iloc[:, :0]
        res = conform(df, schema.get(key), keep)
        assert set(schema.get(key).column_names) <= set(res.frame.columns), name
