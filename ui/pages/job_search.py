"""💼 Job search: applications, saved jobs, alerts & preferences, screening answers, HR contacts."""
from __future__ import annotations

import streamlit as st

from lpa.analytics import common, jobs, network
from ..components import bar, donut, empty, fmt_num, hero, insight, kpis, picker, section, table
from . import run_sections


def render(ctx) -> None:
    """Draw the 💼 Job search page."""
    hero("💼 Job search", "Applications, saved jobs, alerts, screening answers and who can refer you.")
    run_sections(ctx, {"Applications": applications, "Saved jobs": saved, "Alerts & preferences": alerts,
                       "Screening answers": screening, "HR contacts to approach": hr_contacts}, "job_sec")


def _conn(ctx):
    return ctx.memo("conn", lambda: network.prepare_connections(ctx.get("connections"), ctx.rules, ctx.products))


def applications(ctx) -> None:
    """Section 'Applications' of the 💼 Job search page."""
    apps = ctx.period(ctx.get("applications"), "application_date")
    if apps.empty:
        return empty("Job Applications.csv not loaded or none in this period.")
    t = jobs.applications(apps, _conn(ctx), ctx.products)
    kpis([("Applications", fmt_num(len(t))), ("Companies", fmt_num(t["company"].nunique())),
          ("Product-based", fmt_num(t["product_based"].mean() * 100, 0, "%")),
          ("With an HR contact there", fmt_num((t.get("hr_connections_there", 0) > 0).sum() if "hr_connections_there" in t else None))])
    freq = {"Weekly": "W-MON", "Monthly": "MS"}[picker("View by", ["Monthly", "Weekly"], "app_freq")]
    bar(common.counts_by_period(t["applied"], freq), "period", "count", "Applications over time")
    l, r = st.columns(2)
    with l:
        bar(common.top_counts(t["company"], 10, "company"), "company", "count", "Top companies", horizontal=True)
    with r:
        donut(common.top_counts(t["resume"], 8, "resume"), "resume", "count", "Resume versions used")
    table(t, column_config={"link": st.column_config.LinkColumn("Job"),
                            "applied": st.column_config.DatetimeColumn(format="DD MMM YYYY")})


def saved(ctx) -> None:
    """Section 'Saved jobs' of the 💼 Job search page."""
    sj = ctx.period(ctx.get("saved_jobs"), "saved_date")
    if sj.empty:
        return empty("Saved Jobs.csv not loaded or none in this period.")
    r = jobs.saved_vs_applied(sj, ctx.get("applications"))
    kpis([("Saved jobs", fmt_num(r["saved"])), ("Applied to a saved job", fmt_num(r["saved_and_applied"])),
          ("Conversion", fmt_num(r["conversion"], 1, "%")), ("Companies", fmt_num(sj["company_name"].nunique()))])
    if r["conversion"] is not None and r["conversion"] < 10:
        insight("Most saved jobs were never applied to. Review the list below — it's a ready-made shortlist.")
    bar(common.top_counts(sj["job_title"], 10, "title"), "title", "count", "Most saved job titles", horizontal=True)
    table(sj[["saved_date", "job_title", "company_name", "job_url"]].sort_values("saved_date", ascending=False),
          column_config={"job_url": st.column_config.LinkColumn("Job")})


def alerts(ctx) -> None:
    """Section 'Alerts & preferences' of the 💼 Job search page."""
    a = jobs.parse_alerts(ctx.get("job_alerts"))
    p = jobs.preferences(ctx.get("job_preferences"))
    if a.empty and not p:
        return empty("SavedJobAlerts.csv / Job Seeker Preferences.csv not loaded.")
    if len(a):
        section(f"Job alerts ({len(a)})")
        table(a)
    if p:
        section("Your job-seeker preferences")
        for k, v in p.items():
            st.markdown(f"**{k}:** {v}")


def screening(ctx) -> None:
    """Section 'Screening answers' of the 💼 Job search page."""
    sa, sv = ctx.get("screening_answers"), ctx.get("saved_answers")
    if sa.empty and sv.empty:
        return empty("Screening answer files not loaded.")
    t = jobs.question_topics(sa)
    kpis([("Saved screening answers", fmt_num(len(sa))), ("Saved profile answers", fmt_num(len(sv)))], per_row=4)
    bar(t, "topic", "questions", "What employers ask you", horizontal=True)
    st.caption("Answers can include salary and notice period, so they're hidden unless **Show personal details** is on.")
    import pandas as pd
    table(pd.concat([sa[["question", "answer"]], sv[["question", "answer"]]]), sensitive=["answer"], reveal=ctx.reveal)


def hr_contacts(ctx) -> None:
    """Section 'HR contacts to approach' of the 💼 Job search page."""
    c = _conn(ctx)
    if c.empty:
        return empty("Connections.csv not loaded.")
    only_prod = picker("Companies", ["Product-based only", "All companies"], "hr_scope") == "Product-based only"
    t = c[c["is_hr"] & (c["product_based"] if only_prod else True)]
    applied = set(ctx.get("applications")["company_name"].dropna().str.lower())
    t = t.assign(applied_there=t["company"].str.lower().isin(applied))
    kpis([("HR contacts", fmt_num(len(t))), ("At companies you applied to", fmt_num(t["applied_there"].sum()))], per_row=4)
    table(t[["name", "company", "position", "applied_there", "connected_on", "url"]],
          column_config={"url": st.column_config.LinkColumn("Profile"),
                         "connected_on": st.column_config.DateColumn(format="DD MMM YYYY")})
