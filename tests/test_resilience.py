"""Chaos tests: LinkedIn removes columns, renames headers, drops whole files or changes date formats.
The pipeline and every statistic must keep working."""
import random
from datetime import datetime

import pytest

from lpa import schema
from lpa.readers import read_csv_bytes
from lpa.store import Source, build_store
from test_analytics import EMPTY_CALLS  # noqa: F401  (re-used call list below)


def mutate(files: dict[str, bytes], seed: int, mode: str) -> dict[str, bytes]:
    rnd = random.Random(seed)
    out = {}
    for name, raw in files.items():
        if mode == "drop_files" and rnd.random() < 0.4:
            continue                                               # decommissioned file
        df = read_csv_bytes(raw).frame.fillna("")
        cols = list(df.columns)
        if mode == "drop_columns":
            df = df[[c for c in cols if rnd.random() > 0.5] or cols[:1]]
        elif mode == "rename_columns" and cols:
            df = df.rename(columns={c: c + " v2" for c in cols if rnd.random() < 0.5})
        elif mode == "one_column":
            df = df[[rnd.choice(cols)]] if cols else df
        elif mode == "no_rows":
            df = df.iloc[0:0]
        elif mode == "garbage_dates":
            for c in cols:
                if any(w in c.lower() for w in ("date", "time", "on")):
                    df[c] = "someday"
        out[name] = df.to_csv(index=False).encode()
    return out


def all_analytics(store):
    """Run a representative call of every analytics module against this store."""
    from lpa.analytics import account, activity, ads, jobs, learning, messages, network, profile
    from test_analytics import PRODUCTS, RULES, RX
    c = network.prepare_connections(store.get("connections"), RULES, PRODUCTS)
    network.growth(c); network.top_companies(c); network.concentration(c); network.invitations_monthly(store.get("invitations"))
    m = messages.prepare(store.get("messages"), "Demo User"); t = messages.threads(m, RX)
    messages.summary(m, t); messages.needs_reply(t); messages.top_contacts(t)
    jobs.applications(store.get("applications"), c, PRODUCTS); jobs.parse_alerts(store.get("job_alerts"))
    jobs.saved_vs_applied(store.get("saved_jobs"), store.get("applications")); jobs.question_topics(store.get("screening_answers"))
    act = activity.activity_long({k: store.get(k) for k in activity.ACTIVITY_SOURCES})
    activity.creator_ratio(act); activity.daily_calendar(act); activity.post_stats(store.get("shares"))
    activity.search_stats(store.get("search_queries")); activity.top_hashtags(store.get("shares"))
    car = profile.career(store.get("positions"), store.get("education")); profile.total_experience_years(car)
    profile.checklist(profile.profile_card(store.get("profile")), car, profile.skill_list(store.get("skills")), {}, {})
    profile.resume_vs_profile(" ".join(store.get("resume")["private_identity_asset_raw_text"].dropna()), profile.skill_list(store.get("skills")), [])
    learning.summary(store.get("learning")); learning.course_table(store.get("learning"))
    ads.ad_profile(store.get("ad_targeting")); ads.offsite_ads(store.get("lan_ads")); ads.ads_clicked_summary(store.get("ads_clicked"))
    account.logins(store.get("logins")); account.challenges(store.get("security_challenges"), ["India"]); account.payments(store.get("receipts"))


MODES = ["drop_columns", "rename_columns", "one_column", "no_rows", "garbage_dates", "drop_files"]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("seed", range(4))
def test_pipeline_and_statistics_survive(sample_files, mode, seed):
    files = mutate(sample_files, seed, mode)
    store = build_store([Source(n, raw, datetime(2026, 12, 4)) for n, raw in files.items()])
    for spec in schema.ALL_DATASETS:                    # every canonical column always present
        assert set(spec.column_names) <= set(store.get(spec.key).columns)
    all_analytics(store)
    assert store.report is not None and len(store.report.files) == len(files)


def test_report_flags_each_change_type(sample_files):
    files = mutate(sample_files, 1, "garbage_dates")
    rep = build_store([Source(n, raw, datetime(2026, 12, 4)) for n, raw in files.items()]).report
    assert any(i["code"] == "date_format_changed" for f in rep.files for i in f.issues)
    files = mutate(sample_files, 1, "drop_files")
    rep = build_store([Source(n, raw, datetime(2026, 12, 4)) for n, raw in files.items()]).report
    assert rep.not_found
