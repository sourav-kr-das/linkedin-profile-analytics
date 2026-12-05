"""Merging exports, the DataStore guarantees, and config handling."""
from datetime import datetime

import pandas as pd
import pytest

from lpa import config, schema
from lpa.library import export_date, merge_frames, normalize_key
from lpa.store import Source, build_store


# ------------------------------------------------------------------ library
def test_export_date_from_name():
    fb = datetime(2020, 1, 1)
    assert export_date("Basic_LinkedInDataExport_12-04-2026.zip", fb) == pd.Timestamp("2026-12-04")
    assert export_date("Connections.csv", fb) == pd.Timestamp(fb)


def test_normalize_key_dates_and_text():
    assert normalize_key(pd.Series(pd.to_datetime(["2026-01-01 10:00:59"])))[0] == "2026-01-01 10:00"
    assert normalize_key(pd.Series(["  Hello   World "]))[0] == "hello world"


def _st(files: dict[str, list[bytes]]):
    srcs = []
    for i, (name, versions) in enumerate(files.items()):
        for j, raw in enumerate(versions):
            srcs.append(Source(name.replace(".csv", f"_{j + 1}-01-2026.csv") if False else name, raw, datetime(2026, j + 1, 1)))
    return build_store(srcs)


def test_history_dedupes_across_date_formats_newest_wins():
    old = b"CONVERSATION ID,FROM,DATE,CONTENT,FOLDER\nc1,Ann,2026-11-01 10:00:00 UTC,Hi there,INBOX\n"
    new = b"CONVERSATION ID,FROM,DATE,CONTENT,FOLDER\nc1,Ann,11/1/26 10:00 AM,hi  there ,ARCHIVE\nc1,Ann,2026-12-02 09:00:00 UTC,New,INBOX\n"
    st = build_store([Source("messages.csv", old, datetime(2026, 11, 2)), Source("messages.csv", new, datetime(2026, 12, 3))])
    m = st.get("messages")
    assert len(m) == 2 and m.iloc[0]["folder"] == "ARCHIVE"


def test_snapshot_uses_newest_export():
    st = build_store([Source("Skills.csv", b"Name\nSQL\nPython\n", datetime(2026, 1, 1)),
                      Source("Skills.csv", b"Name\nSQL\n", datetime(2026, 2, 1))])
    assert st.get("skills")["name"].tolist() == ["SQL"]


def test_connections_fill_blank_company_from_older_export():
    old = b"First Name,Last Name,URL,Company,Position,Connected On\nAnn,X,u/a,Snowflake,Recruiter,01 Jan 2025\nGone,Y,u/g,TCS,Dev,01 Jan 2025\n"
    new = b"First Name,Last Name,URL,Connected On\nAnn,X,u/a,01 Jan 2025\n"
    st = build_store([Source("Connections.csv", old, datetime(2026, 1, 1)), Source("Connections.csv", new, datetime(2026, 2, 1))])
    c = st.get("connections")
    assert len(c) == 1 and c.loc[0, "company"] == "Snowflake"
    assert "filled" in st.merge_log[0]["how"]


# ------------------------------------------------------------------ store
def test_store_loads_sample(store):
    assert len(store.loaded_keys) >= 40 and store.report.healthy
    assert store.analytics_meta.get("total_followers") == 1234


@pytest.mark.parametrize("key", [d.key for d in schema.ALL_DATASETS])
def test_get_always_returns_every_canonical_column(key):
    empty_store = build_store([])
    df = empty_store.get(key)
    assert df.empty and list(df.columns) == schema.get(key).column_names


def test_one_bad_file_does_not_stop_others():
    st = build_store([Source("Votes.csv", bytes(range(256)) * 10, datetime.now()),
                      Source("Skills.csv", b"Name\nSQL\n", datetime.now()),
                      Source("broken.zip", b"PK\x03\x04junk", datetime.now())])
    assert st.has("skills") and st.load_problems
    assert {f.status for f in st.report.files} >= {"UNREADABLE", "OK"}


def test_same_file_in_two_archives_loaded_once(sample_archive):
    once = build_store([Source("A_12-01-2026.zip", sample_archive, datetime.now())])
    twice = build_store([Source("A_12-01-2026.zip", sample_archive, datetime.now()),
                         Source("B_12-04-2026.zip", sample_archive, datetime.now())])
    assert twice.merge_log == once.merge_log                     # nothing counted twice


def test_unknown_file_kept_for_explorer():
    st = build_store([Source("Future_Feature.csv", b"A,B\n1,2\n", datetime.now())])
    assert "Future_Feature.csv" in st.unknown


# ------------------------------------------------------------------ config
def test_config_defaults_and_merge(tmp_path):
    cfg, err = config.load_config(tmp_path / "missing.json")
    assert err and cfg["timezone"] == config.DEFAULTS["timezone"]
    p = tmp_path / "c.json"
    p.write_text('{"checklist": {"min_skills": 9}, "custom": 1}')
    cfg, err = config.load_config(p)
    assert err is None and cfg["checklist"]["min_skills"] == 9 and cfg["checklist"]["good_skills"] == 15 and cfg["custom"] == 1
    p.write_text("{broken")
    assert config.load_config(p)[1]
    config.save_config({"a": 1}, tmp_path / "x" / "c.json")
    assert (tmp_path / "x" / "c.json").exists()


def test_shipped_config_is_valid():
    from pathlib import Path
    cfg, err = config.load_config(Path(__file__).resolve().parents[1] / "config" / "config.json")
    assert err is None and cfg["target_roles"] and cfg["hr_keywords"]


def test_keyword_rules():
    rx = config.kw_regex(["recruit*", "hr"])
    assert rx.search("Senior Recruiter") and rx.search("HR Partner") and not rx.search("Chrome dev")
    assert not config.kw_regex([]).search("anything")
    rules = config.build_role_rules({"hr_keywords": ["talent"], "role_groups": [{"group": "Data", "keywords": ["data"]}, "bad"]})
    assert config.classify_role("Talent Lead", rules) == "HR / Recruiting"
    assert config.classify_role("Data Engineer", rules) == "Data"
    assert config.classify_role("Chef", rules) == "Other" and config.classify_role(None, rules) == "Unknown"


def test_product_companies(tmp_path):
    p = tmp_path / "p.txt"
    p.write_text("# comment\nSnowflake\n\n")
    assert config.load_product_companies(p) == ["Snowflake"]
    assert config.load_product_companies(tmp_path / "none.txt") == []
    assert config.is_product_company("Snowflake Inc.", ["snowflake"]) and not config.is_product_company(pd.NA, ["x"])
