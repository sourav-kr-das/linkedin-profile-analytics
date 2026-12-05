"""👥 Network: connections, growth, invitations, following."""
from __future__ import annotations

import plotly.express as px
import streamlit as st

from lpa.analytics import network
from ..components import bar, chart, donut, download, empty, fmt_num, hero, insight, kpis, picker, section, table
from . import run_sections


def render(ctx) -> None:
    """Draw the 👥 Network page."""
    hero("👥 Network", "Who you're connected to, how your network grows, and who you follow.")
    run_sections(ctx, {"Connections": connections, "Growth": growth, "Invitations": invitations,
                       "Following": following}, "net_sec")


def _conn(ctx):
    return ctx.memo("conn", lambda: network.prepare_connections(ctx.get("connections"), ctx.rules, ctx.products))


def connections(ctx) -> None:
    """Section 'Connections' of the 👥 Network page."""
    c = _conn(ctx)
    if c.empty:
        return empty("Connections.csv not loaded. In LinkedIn: Data privacy → Get a copy of your data → Connections.")
    comp = network.data_completeness(c)
    if comp and comp["company"] < 50:
        insight(f"Only **{comp['company']}%** of connections include a company. LinkedIn may have removed these "
                "columns; upload an older export too and the app fills the gaps.", warn=True)
    views = {
        "Everyone": lambda d: d, "HR at product-based companies": lambda d: d[d["is_hr"] & d["product_based"]],
        "All HR / recruiters": lambda d: d[d["is_hr"]], "Product-based companies": lambda d: d[d["product_based"]],
        "Leadership": lambda d: d[d["role_group"] == "Leadership"],
    }
    a, b, c3 = st.columns(3)
    with a:
        view = picker("Quick view", list(views), "net_view")
    with b:
        company = picker("Company", ["All companies"] + network.top_companies(c, 200)["company"].tolist(), "net_company")
    with c3:
        role = picker("Role group", ["All roles"] + sorted(c["role_group"].unique()), "net_role")
    search = st.text_input("Search name, company or position", key="net_search", placeholder="e.g. Snowflake, recruiter")
    f = views[view](ctx.period(c, "connected_on"))
    if company != "All companies":
        f = f[f["company"] == company]
    if role != "All roles":
        f = f[f["role_group"] == role]
    if search:
        s = search.lower()
        f = f[(f["name"] + " " + f["company"] + " " + f["position"]).str.lower().str.contains(s, regex=False)]
    kpis([("Connections", fmt_num(len(f)), f"of {len(c):,}"), ("Companies", fmt_num(f.loc[f["company"] != "", "company"].nunique())),
          ("HR / recruiters", fmt_num(f["is_hr"].sum())), ("At product companies", fmt_num(f["product_based"].sum()))])
    l, r = st.columns(2)
    with l:
        bar(network.top_companies(f, 12), "company", "connections", "Top companies", horizontal=True, height=380)
    with r:
        donut(f["role_group"].value_counts().rename_axis("role").reset_index(name="n"), "role", "n", "Role mix", 380)
    cols = ["name", "company", "position", "role_group", "product_based", "connected_on", "url", "email_address"]
    table(f[cols].sort_values("connected_on", ascending=False), sensitive=["email_address"], reveal=ctx.reveal,
          column_config={"url": st.column_config.LinkColumn("Profile"),
                         "connected_on": st.column_config.DateColumn("Connected", format="DD MMM YYYY")})
    download(f[cols[:-1]], "connections.csv")


def growth(ctx) -> None:
    """Section 'Growth' of the 👥 Network page."""
    c = _conn(ctx)
    if c.empty:
        return empty("Connections.csv not loaded.")
    freq = {"Monthly": "MS", "Quarterly": "QS", "Yearly": "YS"}[picker("View by", ["Monthly", "Quarterly", "Yearly"], "net_freq")]
    g = network.growth(ctx.period(c, "connected_on"), freq)
    if g.empty:
        return empty("No connections in this period.")
    kpis([("New in period", fmt_num(g["count"].sum())), ("Best period", f"{g.loc[g['count'].idxmax(), 'period']:%b %Y}"),
          ("Avg per period", fmt_num(g["count"].mean(), 1)), ("Top-10 company share", fmt_num(network.concentration(c), 1, "%"))])
    fig = px.bar(g, x="period", y="count", title="New connections")
    fig.add_scatter(x=g["period"], y=g["total"], name="Cumulative (period)", yaxis="y2", line=dict(color="#E7A33E", width=3))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False))
    chart(fig, 380)
    by_year = c.dropna(subset=["year"]).groupby("year").size().reset_index(name="connections")
    by_year["year"] = by_year["year"].astype(int).astype(str)
    bar(by_year, "year", "connections", "Connections by year joined")


def invitations(ctx) -> None:
    """Section 'Invitations' of the 👥 Network page."""
    inv = ctx.period(ctx.get("invitations"), "sent_at")
    if inv.empty:
        return empty("Invitations.csv not loaded or none in this period.")
    s = network.invitations_summary(inv)
    kpis([("Invitations", fmt_num(s["total"])), ("Received", fmt_num(s["incoming"])), ("Sent", fmt_num(s["outgoing"])),
          ("With a personal note", fmt_num(s["with_note"]))])
    st.caption("LinkedIn's file lists invitations still on record (usually pending ones), not every accepted request.")
    m = network.invitations_monthly(inv)
    fig = px.bar(m, x="period", y="count", color="direction", barmode="group", title="Invitations per month")
    chart(fig, 340)
    if s["outgoing"]:
        rate = s["with_note"] / max(s["outgoing"], 1) * 100
        if rate < 20:
            insight(f"Only **{rate:.0f}%** of invitations carry a note. A one-line note usually improves acceptance.")


def following(ctx) -> None:
    """Section 'Following' of the 👥 Network page."""
    mf, cf = ctx.get("member_follows"), ctx.get("company_follows")
    if mf.empty and cf.empty:
        return empty("Member_Follows.csv / Company Follows.csv not loaded.")
    s = network.follows_summary(mf, cf)
    kpis([("People you follow", fmt_num(s["people_following"])), ("People unfollowed", fmt_num(s["people_unfollowed"])),
          ("Companies you follow", fmt_num(s["companies_following"])),
          ("Product companies followed", fmt_num(cf["organization"].apply(lambda x: x is not None and any(p.lower() in str(x).lower() for p in ctx.products)).sum()))])
    l, r = st.columns(2)
    with l:
        g = cf.dropna(subset=["followed_on"]).assign(year=lambda d: d["followed_on"].dt.year.astype(str))
        bar(g.groupby("year").size().reset_index(name="companies"), "year", "companies", "Companies followed per year")
    with r:
        g = mf.dropna(subset=["date"]).assign(month=lambda d: d["date"].dt.to_period("M").dt.to_timestamp())
        bar(g.groupby(["month", "status"]).size().reset_index(name="people"), "month", "people",
            "People followed / unfollowed per month", color="status")
    table(cf.sort_values("followed_on", ascending=False)[["organization", "followed_on"]],
          column_config={"followed_on": st.column_config.DateColumn("Followed", format="DD MMM YYYY")})
