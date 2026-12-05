"""The registry itself: consistent, unambiguous, and header normalization works."""
import pytest

from lpa import schema


def test_keys_unique():
    keys = [d.key for d in schema.ALL_DATASETS]
    assert len(keys) == len(set(keys))


def test_file_names_map_to_one_dataset_each():
    seen = {}
    for d in schema.DATASETS:
        for f in d.files:
            n = schema.normalize_header(f)
            assert n not in seen, f"{f} used by {seen.get(n)} and {d.key}"
            seen[n] = d.key


@pytest.mark.parametrize("ds", schema.ALL_DATASETS, ids=lambda d: d.key)
def test_dataset_definition_is_valid(ds):
    names = ds.column_names
    assert len(names) == len(set(names)), "duplicate canonical columns"
    assert all(n == n.lower() and " " not in n for n in names), "canonical names must be snake_case"
    assert set(ds.dedupe) <= set(names), "dedupe keys must be canonical columns"
    assert ds.merge in ("snapshot", "history")
    assert all(c.kind in ("text", "date", "number", "url") for c in ds.columns)


@pytest.mark.parametrize("raw,expected", [
    ("Content Last Watched Date (if viewed)", "content last watched date if viewed"),
    ("Company Names.1", "company names"),
    ("  ALERT_PARAMETERS ", "alert parameters"),
    ("Ad Title/Id", "ad title id"),
])
def test_normalize_header(raw, expected):
    assert schema.normalize_header(raw) == expected


@pytest.mark.parametrize("raw,variant", [("ShareLink", "share link"), ("inviterProfileUrl", "inviter profile url"),
                                         ("FullName", "full name"), ("savedItem", "saved item")])
def test_camel_case_variants(raw, variant):
    assert variant in schema.header_variants(raw)


@pytest.mark.parametrize("name,stem", [("Jobs/Job Applications.csv", "job applications"),
                                       ("Connections (1).csv", "connections"), ("Job Applications_2.csv", "job applications"),
                                       ("Receipts_v2.csv", "receipts v2")])
def test_normalize_file_stem(name, stem):
    assert schema.normalize_file_stem(name) == stem
