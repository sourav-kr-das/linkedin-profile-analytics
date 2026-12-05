"""🏠 Overview: profile card, headline numbers, activity calendar and top insights."""
from __future__ import annotations

import plotly.express as px
import streamlit as st

from lpa.analytics import account, activity, common, profile
from ..components import chart, empty, fmt_num, hero, insight, kpis, safe_section, section
from . import insights as ins


def render(ctx) -> None:
    """Draw the 🏠 Overview page."""
    card = profile.profile_card(ctx.get("profile"))
    hero(f"👋 {card.get('name') or 'Your LinkedIn'}",
         " · ".join(x for x in [card.get("headline", "")[:140], card.get("location")] if x)
         or "Upload your LinkedIn data to begin.")
    if not ctx.store.loaded_keys:
        empty("No data yet. Use **📂 Add / manage data** in the sidebar to upload your LinkedIn archive (.zip) or CSV files.")
        return

    with safe_section("Key numbers"):
        car = ctx.memo("career", lambda: profile.career(ctx.get("positions"), ctx.get("education")))
        act = ctx.memo("activity", lambda: activity.activity_long({k: ctx.get(k) for k in activity.ACTIVITY_SOURCES}))
        st_ = common.streaks(act["date"])
        kpis([
            ("Connections", fmt_num(len(ctx.get("connections"))) if ctx.has("connections") else "—"),
            ("Experience", fmt_num(profile.total_experience_years(car), 1, " yrs")),
            ("Member for", fmt_num(account.account_age_years(ctx.get("registration")), 1, " yrs")),
            ("Skills", fmt_num(len(profile.skill_list(ctx.get("skills"))))),
            ("Posts", fmt_num(len(ctx.get("shares")))),
            ("Active days (all time)", fmt_num(st_["active_days"]), None, "Days with any post, comment, reaction, repost, vote, save or upload"),
            ("Longest streak", fmt_num(st_["longest"], 0, " days")),
            ("Current streak", fmt_num(st_["current"], 0, " days")),
        ])

    left, right = st.columns([3, 2], gap="large")
    with left, safe_section("Activity calendar"):
        cal = activity.daily_calendar(act)
        section("Activity in the last 12 months", "Each square is a day; darker = more activity.")
        if cal["count"].sum() == 0:
            empty("No activity in the last 12 months.")
        else:
            grid = cal.pivot_table(index="weekday", columns="week", values="count", aggfunc="sum").fillna(0)
            grid.index = [common.DAYS[i][:3] for i in grid.index]
            fig = px.imshow(grid, color_continuous_scale=["#EEF3F8", "#9CC3EA", "#0A66C2", "#063F7A"], aspect="auto")
            fig.update_xaxes(showticklabels=False, title=None)
            fig.update_layout(coloraxis_showscale=False)
            chart(fig, 230, legend=False)
        mix = ctx.period(act, "date")["type"].value_counts().rename_axis("type").reset_index(name="count")
        if len(mix):
            fig = px.bar(mix, x="count", y="type", orientation="h", title=f"What you did · {ctx.period_label}")
            fig.update_yaxes(categoryorder="total ascending", title=None)
            chart(fig, 300, legend=False)
    with right, safe_section("Top insights"):
        section("💡 Top insights")
        items = ins.collect(ctx)
        if not items:
            empty("Load more data to unlock insights.")
        for text, warn in items[:8]:
            insight(text, warn)

