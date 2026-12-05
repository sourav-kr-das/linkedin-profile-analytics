"""💬 Messages: overview, needs-reply, recruiter leads, top contacts, search."""
from __future__ import annotations

import plotly.express as px
import streamlit as st

from lpa.analytics import common, messages, network, profile
from ..components import bar, chart, donut, empty, fmt_num, heatmap, hero, kpis, picker, table
from . import run_sections


def render(ctx) -> None:
    """Draw the 💬 Messages page."""
    hero("💬 Messages", "Inbox statistics, conversations waiting for you and recruiter leads.")
    run_sections(ctx, {"Overview": overview, "Needs reply": needs_reply, "Recruiter leads": recruiters,
                       "Top contacts": contacts, "Search messages": search}, "msg_sec")


def _data(ctx):
    name = profile.profile_card(ctx.get("profile")).get("name", "")
    m = ctx.memo("msg", lambda: messages.prepare(ctx.get("messages"), name))
    conn = ctx.memo("conn", lambda: network.prepare_connections(ctx.get("connections"), ctx.rules, ctx.products))
    hr = set(conn.loc[conn["is_hr"], "name"].str.lower()) if len(conn) else set()
    t = ctx.memo("threads", lambda: messages.threads(m, ctx.recruiter_rx, hr))
    return ctx.period(m, "date"), t[t["last"].between(*_bounds(ctx))] if len(t) else t


def _bounds(ctx):
    import pandas as pd
    return (ctx.start or pd.Timestamp.min, (ctx.end + pd.Timedelta(days=1)) if ctx.end is not None else pd.Timestamp.max)


def _threads_table(ctx, t):
    cols = ["with", "last", "days_since_last", "messages", "recruiter"] + (["last_message"] if ctx.reveal else [])
    table(t[cols], column_config={"last": st.column_config.DatetimeColumn("Last message", format="DD MMM YYYY"),
                                  "days_since_last": st.column_config.NumberColumn("Days ago")})
    if not ctx.reveal:
        st.caption("Message text is hidden. Turn on **Show personal details** in 🛠️ Settings › Privacy to see previews.")


def overview(ctx) -> None:
    """Section 'Overview' of the 💬 Messages page."""
    m, t = _data(ctx)
    if m.empty:
        return empty("messages.csv not loaded or no messages in this period.")
    s = messages.summary(m, t)
    kpis([("Conversations", fmt_num(s["conversations"])), ("Messages", fmt_num(s["messages"])),
          ("Sent / received", f"{s['sent']:,} / {s['received']:,}"), ("Reply rate", fmt_num(s["reply_rate"], 0, "%")),
          ("Median reply time", fmt_num(s["median_reply_hours"], 1, " h")), ("Recruiter threads", fmt_num(s["recruiter_threads"])),
          ("Attachments", fmt_num(s["attachments"])),
          ("AI assistant / coach messages", fmt_num(len(ctx.get("assistant_messages"))))])
    freq = {"Monthly": "MS", "Weekly": "W-MON", "Yearly": "YS"}[picker("View by", ["Monthly", "Weekly", "Yearly"], "msg_freq")]
    parts = []
    for who, sub in (("Sent", m[m["is_me"]]), ("Received", m[~m["is_me"]])):
        c = common.counts_by_period(sub["date"], freq)
        c["who"] = who
        parts.append(c)
    import pandas as pd
    chart(px.bar(pd.concat(parts), x="period", y="count", color="who", barmode="group", title="Messages over time"), 340)
    l, r = st.columns([3, 2])
    with l:
        heatmap(common.weekday_hour(m["date"], ctx.tz), f"When messages happen ({ctx.tz})")
    with r:
        donut(m["folder"].fillna("INBOX").value_counts().rename_axis("folder").reset_index(name="n"), "folder", "n", "By folder", 300)


def needs_reply(ctx) -> None:
    """Section 'Needs reply' of the 💬 Messages page."""
    _, t = _data(ctx)
    nr = messages.needs_reply(t)
    a, b = st.columns(2)
    with a:
        age = picker("Last message within", ["30 days", "90 days", "1 year", "Any time"], "nr_age", 1)
    with b:
        kind = picker("Show", ["All conversations", "Recruiter / job only"], "nr_kind")
    if age != "Any time" and len(nr):
        nr = nr[nr["days_since_last"] <= {"30 days": 30, "90 days": 90, "1 year": 365}[age]]
    if kind != "All conversations" and len(nr):
        nr = nr[nr["recruiter"]]
    kpis([("Waiting for your reply", fmt_num(len(nr))), ("Recruiter / job", fmt_num(nr["recruiter"].sum() if len(nr) else 0))], per_row=4)
    if nr.empty:
        return empty("Nothing waiting for you. 🎉")
    _threads_table(ctx, nr)


def recruiters(ctx) -> None:
    """Section 'Recruiter leads' of the 💬 Messages page."""
    _, t = _data(ctx)
    rc = t[t["recruiter"]] if len(t) else t
    if rc.empty:
        return empty("No recruiter / job conversations detected in this period.")
    kpis([("Recruiter conversations", fmt_num(len(rc))), ("You replied", fmt_num(rc["replied"].mean() * 100, 0, "%")),
          ("Waiting on you", fmt_num((~rc["last_from_me"]).sum())), ("Last 90 days", fmt_num((rc["days_since_last"] <= 90).sum()))])
    st.caption("Detected from keywords (🛠️ Settings › Rules) or because the sender is an HR connection.")
    bar(common.counts_by_period(rc["first"], "MS"), "period", "count", "New recruiter conversations per month")
    _threads_table(ctx, rc)


def contacts(ctx) -> None:
    """Section 'Top contacts' of the 💬 Messages page."""
    _, t = _data(ctx)
    n = picker("How many", [10, 20, 50], "msg_top")
    tc = messages.top_contacts(t, n)
    if tc.empty:
        return empty("No conversations in this period.")
    bar(tc, "with", "messages", "Who you message most", horizontal=True, height=max(300, 26 * len(tc)))
    table(tc, column_config={"last": st.column_config.DatetimeColumn(format="DD MMM YYYY")})


def search(ctx) -> None:
    """Section 'Search messages' of the 💬 Messages page."""
    m, _ = _data(ctx)
    q = st.text_input("Search text, subject or sender", key="msg_q", placeholder="e.g. Snowflake, interview")
    if not q:
        return st.caption("Type to search your messages (searches run only on this computer).")
    hit = m[(m["content"].fillna("") + " " + m["subject"].fillna("") + " " + m["from"].fillna(""))
            .str.contains(q, case=False, regex=False)]
    st.caption(f"{len(hit)} messages found")
    table(hit[["date", "from", "subject", "content"]].sort_values("date", ascending=False),
          sensitive=["content"], reveal=ctx.reveal)
