"""Every statistics function: correct on sample data, and safe on empty input."""
import re

import pandas as pd
import pytest

from lpa.analytics import account, activity, ads, common, content, jobs, learning, messages, network, profile
from lpa.config import build_role_rules, kw_regex

RULES = build_role_rules({"hr_keywords": ["recruit*", "talent", "hr"],
                          "role_groups": [{"group": "Data", "keywords": ["data", "engineer*"]}]})
PRODUCTS = ["Snowflake", "Microsoft", "Google", "Amazon", "Databricks", "Razorpay", "Swiggy", "Flipkart"]
RX = kw_regex(["opportunit*", "notice period", "role"])


# ------------------------------------------------------------------ common
def test_counts_and_cumulative():
    d = pd.Series(pd.to_datetime(["2026-01-05", "2026-01-20", "2026-03-01"]))
    c = common.cumulative(d, "MS")
    assert c["count"].tolist() == [2, 0, 1] and c["total"].tolist() == [2, 2, 3]
    assert common.counts_by_period(pd.Series([], dtype="datetime64[ns]")).empty


def test_filter_period():
    df = pd.DataFrame({"d": pd.to_datetime(["2026-01-01", "2026-06-01", None])})
    assert len(common.filter_period(df, "d", pd.Timestamp("2026-05-01"), None)) == 1
    assert len(common.filter_period(df, "d", None, None)) == 2
    assert len(common.filter_period(df, "missing", None, None)) == 3


def test_weekday_hour_grid_shape():
    g = common.weekday_hour(pd.Series(pd.to_datetime(["2026-01-05 03:30"])), "UTC")
    assert g.shape == (7, 24) and g.loc["Monday", 3] == 1


def test_streaks():
    d = pd.Series(pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-10", "2026-01-11"]))
    s = common.streaks(d, today="2026-01-12")
    assert s == {"longest": 3, "current": 2, "active_days": 5}
    assert common.streaks(pd.Series([], dtype="datetime64[ns]"))["longest"] == 0


def test_explode_top_words_pct():
    assert common.explode_list(pd.Series(["a; b", None, "c"])).tolist() == ["a", "b", "c"]
    assert common.top_words(pd.Series(["snowflake sql", "snowflake"]), 1).iloc[0].tolist() == ["snowflake", 2]
    assert common.pct(1, 4) == 25.0 and common.pct(1, 0) is None


# ------------------------------------------------------------------ profile
def test_profile_and_career(store):
    card = profile.profile_card(store.get("profile"))
    assert card["name"] == "Demo User" and "Snowflake" in card["headline"]
    car = profile.career(store.get("positions"), store.get("education"), today="2026-12-04")
    assert set(car["type"]) == {"Work", "Education"} and car["current"].sum() == 1
    assert 4.0 <= profile.total_experience_years(car) <= 4.6


def test_overlapping_jobs_counted_once():
    pos = pd.DataFrame({"company_name": ["A", "B"], "title": ["x", "y"], "location": "", "description": "",
                        "started_on": pd.to_datetime(["2020-01-01", "2020-06-01"]),
                        "finished_on": pd.to_datetime(["2021-01-01", "2021-01-01"])})
    edu = pd.DataFrame(columns=["school_name", "degree_name", "notes", "start_date", "end_date"])
    assert profile.total_experience_years(profile.career(pos, edu)) == 1.0


def test_skill_aliases_and_resume_gap(store):
    assert profile.skill_aliases("Amazon Web Services (AWS)") >= {"aws", "amazon web services"}
    resume = store.get("resume")["private_identity_asset_raw_text"].iloc[0]
    r = profile.resume_vs_profile(resume, profile.skill_list(store.get("skills")), [])
    assert "Time Travel" in r["resume_only"] and "Zero-Copy Cloning" in r["resume_only"]
    assert "Snowflake" not in r["resume_only"]                       # already on the profile
    assert not any(x in r["resume_only"] for x in ("Programming", "Cloud", "Tools"))   # category labels dropped
    assert profile.resume_vs_profile("", ["SQL"], [])["profile_only"] == ["SQL"]


def test_certifications_and_checklist(store):
    c = profile.certification_status(store.get("certifications"), today="2026-12-04")
    assert set(c["status"]) == {"Valid", "Expired"}
    items = profile.checklist(profile.profile_card(store.get("profile")),
                              profile.career(store.get("positions"), store.get("education")),
                              profile.skill_list(store.get("skills")), {"education": 1}, {})
    assert len(items) == 13 and all(isinstance(done, bool) for _, done, _ in items)


# ------------------------------------------------------------------ network
def test_network(store):
    c = network.prepare_connections(store.get("connections"), RULES, PRODUCTS)
    assert len(c) == 300 and c["is_hr"].any() and c["product_based"].any()
    assert network.top_companies(c, 5)["connections"].is_monotonic_decreasing
    assert 0 < network.concentration(c) <= 100
    assert network.data_completeness(c)["company"] == 100.0
    s = network.invitations_summary(store.get("invitations"))
    assert s["incoming"] + s["outgoing"] == s["total"] == 60
    assert set(network.invitations_monthly(store.get("invitations"))["direction"]) == {"Incoming", "Outgoing"}
    f = network.follows_summary(store.get("member_follows"), store.get("company_follows"))
    assert f["companies_following"] == 10


# ------------------------------------------------------------------ messages
def test_messages(store):
    m = messages.prepare(store.get("messages"), "Demo User")
    assert m["is_me"].any() and (~m["is_me"]).any()
    t = messages.threads(m, RX, today="2026-12-04")
    assert len(t) == m["conversation_id"].nunique() and t["recruiter"].any()
    s = messages.summary(m, t)
    assert s["sent"] + s["received"] == s["messages"] and s["median_reply_hours"] is not None
    nr = messages.needs_reply(t)
    assert (~nr["last_from_me"]).all() and not nr["folder"].str.contains("ARCHIV").any()
    assert len(messages.top_contacts(t, 3)) <= 3


def test_who_am_i_falls_back_to_most_frequent_sender():
    df = pd.DataFrame({"from": ["Me Me", "Me Me", "Other"]})
    assert messages.who_am_i(df, "Wrong Name") == "me me"


# ------------------------------------------------------------------ jobs
def test_jobs(store):
    c = network.prepare_connections(store.get("connections"), RULES, PRODUCTS)
    a = jobs.applications(store.get("applications"), c, PRODUCTS)
    assert len(a) == 25 and {"connections_there", "hr_connections_there"} <= set(a.columns)
    sv = jobs.saved_vs_applied(store.get("saved_jobs"), store.get("applications"))
    assert sv["saved_and_applied"] == 10 and sv["conversion"] == pytest.approx(33.3, 0.1)
    al = jobs.parse_alerts(store.get("job_alerts"))
    assert al["keywords"].tolist() == ["Data Engineer", "Snowflake Developer"] and (al["workplace"] == "Remote").all()
    p = jobs.preferences(store.get("job_preferences"))
    assert "Phone number" not in p and p["Open to recruiters"] == "Yes"
    topics = jobs.question_topics(store.get("screening_answers")).set_index("topic")["questions"]
    assert topics["Salary / CTC"] == 1 and topics["Experience (years)"] == 1


def test_job_id_matching_ignores_url_format():
    s = pd.DataFrame({"job_url": ["http://www.linkedin.com/jobs/view/4368691109?trk=x"]})
    a = pd.DataFrame({"job_url": ["https://linkedin.com/jobs/view/4368691109/"]})
    assert jobs.saved_vs_applied(s, a)["saved_and_applied"] == 1


# ------------------------------------------------------------------ activity / learning / ads / account / content
def test_activity(store):
    act = activity.activity_long({k: store.get(k) for k in activity.ACTIVITY_SOURCES})
    assert set(act["type"]) >= {"Posts", "Comments", "Reactions", "Media uploads"}
    cr = activity.creator_ratio(act)
    assert cr["created"] + cr["engaged"] == len(act)
    cal = activity.daily_calendar(act, today="2026-12-04")
    assert len(cal) == 371 and cal["weekday"].between(0, 6).all()
    ps = activity.post_stats(store.get("shares"))
    assert (ps["hashtags"] == 2).all()
    assert activity.top_hashtags(store.get("shares")).iloc[0]["posts"] == 30
    ss = activity.search_stats(store.get("search_queries"), ["jobs"])
    assert ss["total"] == 400 and set(ss["categories"]["category"]) >= {"Jobs & hiring", "Data & cloud tech"}
    assert activity.search_category("Riya Sharma") == "People & other"


def test_learning_ads_account_content(store):
    s = learning.summary(store.get("learning"))
    assert s["items"] == 4 and s["watched"] == 4 and 0 <= s["completion_rate"] <= 100
    assert set(learning.course_table(store.get("learning"))["status"]) <= {"Completed", "In progress", "Not started"}
    prof = ads.ad_profile(store.get("ad_targeting"))
    assert "Member skills" in prof and "Apache Kafka" in prof["Member skills"]
    assert sum(1 for k in prof if k.startswith("Company names")) == 1          # .1 duplicates combined
    assert ads.ads_clicked_summary(store.get("ads_clicked"))["clicks"] == 40
    off = ads.offsite_ads(store.get("lan_ads"))
    assert off["impressions"] + off["clicks"] == 30
    assert ads.inference_table(store.get("inferences"))["applies"].tolist() == [True, False]
    assert account.parse_user_agent("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Mobile Safari")["os"] == "iOS"
    assert account.parse_user_agent(None)["app"] == "Unknown"
    ch = account.challenges(store.get("security_challenges"), ["India"])
    assert set(ch["unusual"]["country"]) <= {"Australia"}
    assert account.payments(store.get("receipts"))["total_by_currency"] == {"INR": 499.49}
    assert account.account_age_years(store.get("registration"), today="2026-09-20") == 6.0
    t = content.period_totals(store.get("analytics_daily"))
    assert t["days"] == 90 and 0 < t["engagement_rate"] < 100
    assert content.posts_ranked(store.get("analytics_posts"))["impressions"].is_monotonic_decreasing


# ------------------------------------------------------------------ empty-input safety (every public function)
def _empty(key):
    from lpa.store import build_store
    return build_store([]).get(key)


EMPTY_CALLS = [
    lambda: profile.profile_card(_empty("profile")),
    lambda: profile.total_experience_years(profile.career(_empty("positions"), _empty("education"))),
    lambda: profile.skill_list(_empty("skills")),
    lambda: profile.endorsement_counts(_empty("endorsements")),
    lambda: profile.certification_status(_empty("certifications")),
    lambda: profile.checklist({}, profile.career(_empty("positions"), _empty("education")), [], {}, {}),
    lambda: network.prepare_connections(_empty("connections"), RULES, PRODUCTS),
    lambda: network.growth(_empty("connections")),
    lambda: network.top_companies(_empty("connections")),
    lambda: network.concentration(_empty("connections")),
    lambda: network.data_completeness(_empty("connections")),
    lambda: network.invitations_summary(_empty("invitations")),
    lambda: network.invitations_monthly(_empty("invitations")),
    lambda: network.follows_summary(_empty("member_follows"), _empty("company_follows")),
    lambda: messages.summary(messages.prepare(_empty("messages")), messages.threads(messages.prepare(_empty("messages")), RX)),
    lambda: messages.needs_reply(messages.threads(messages.prepare(_empty("messages")), RX)),
    lambda: messages.top_contacts(messages.threads(messages.prepare(_empty("messages")), RX)),
    lambda: jobs.applications(_empty("applications"), None, PRODUCTS),
    lambda: jobs.saved_vs_applied(_empty("saved_jobs"), _empty("applications")),
    lambda: jobs.parse_alerts(_empty("job_alerts")),
    lambda: jobs.preferences(_empty("job_preferences")),
    lambda: jobs.question_topics(_empty("screening_answers")),
    lambda: activity.creator_ratio(activity.activity_long({})),
    lambda: activity.daily_calendar(activity.activity_long({})),
    lambda: activity.post_stats(_empty("shares")),
    lambda: activity.top_hashtags(_empty("shares")),
    lambda: activity.search_stats(_empty("search_queries")),
    lambda: activity.comment_stats(_empty("comments")),
    lambda: learning.summary(_empty("learning")),
    lambda: learning.course_table(_empty("learning")),
    lambda: learning.topics(_empty("learning")),
    lambda: ads.ad_profile_sizes(ads.ad_profile(_empty("ad_targeting"))),
    lambda: ads.ads_clicked_summary(_empty("ads_clicked")),
    lambda: ads.offsite_ads(_empty("lan_ads")),
    lambda: ads.inference_table(_empty("inferences")),
    lambda: account.logins(_empty("logins")),
    lambda: account.challenges(_empty("security_challenges"), ["India"]),
    lambda: account.payments(_empty("receipts")),
    lambda: account.account_age_years(_empty("registration")),
    lambda: account.privacy_checks(lambda k: False, _empty("emails"), 0, _empty("security_challenges"), []),
    lambda: content.period_totals(_empty("analytics_daily")),
    lambda: content.weekly(_empty("analytics_daily")),
    lambda: content.posts_ranked(_empty("analytics_posts")),
]


@pytest.mark.parametrize("call", EMPTY_CALLS, ids=[f"empty_{i}" for i in range(len(EMPTY_CALLS))])
def test_empty_input_never_raises(call):
    call()
