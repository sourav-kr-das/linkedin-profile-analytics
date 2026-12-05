"""📣 Activity: overview, posts, engagement given, searches, saves & media."""
from __future__ import annotations

import plotly.express as px
import streamlit as st

from lpa.analytics import activity, common
from ..components import bar, chart, donut, empty, fmt_num, heatmap, hero, insight, kpis, picker, table
from . import run_sections


def render(ctx) -> None:
    """Draw the 📣 Activity page."""
    hero("📣 Activity", "What you post, comment, react to, save and search for.")
    run_sections(ctx, {"Overview": overview, "Posts": posts, "Engagement you give": engagement,
                       "Searches": searches, "Saves, polls & media": saves}, "act_sec")


def _act(ctx):
    act = ctx.memo("activity", lambda: activity.activity_long({k: ctx.get(k) for k in activity.ACTIVITY_SOURCES}))
    return ctx.period(act, "date")


def overview(ctx) -> None:
    """Section 'Overview' of the 📣 Activity page."""
    act = _act(ctx)
    if act.empty:
        return empty("No activity files (Shares, Comments, Reactions…) loaded, or nothing in this period.")
    cr, stk = activity.creator_ratio(act), common.streaks(act["date"])
    kpis([("Total actions", fmt_num(len(act))), ("Created", fmt_num(cr["created"]), None, "Posts, comments, reposts, uploads"),
          ("Engaged", fmt_num(cr["engaged"]), None, "Reactions, poll votes, saves"),
          ("Creator share", fmt_num(cr["creator_share"], 0, "%")), ("Active days", fmt_num(stk["active_days"])),
          ("Longest streak", fmt_num(stk["longest"], 0, " days"))], per_row=3)
    freq = {"Monthly": "MS", "Weekly": "W-MON", "Yearly": "YS"}[picker("View by", ["Monthly", "Weekly", "Yearly"], "act_freq")]
    g = act.set_index("date").groupby("type").resample(freq).size().reset_index(name="count")
    chart(px.bar(g, x="date", y="count", color="type", title="Activity over time"), 380)
    heatmap(common.weekday_hour(act["date"], ctx.tz), f"When you're active ({ctx.tz})")


def posts(ctx) -> None:
    """Section 'Posts' of the 📣 Activity page."""
    sh = ctx.period(ctx.get("shares"), "date")
    if sh.empty:
        return empty("Shares.csv not loaded or no posts in this period.")
    p = activity.post_stats(sh)
    kpis([("Posts", fmt_num(len(p))), ("Avg. length", fmt_num(p["words"].mean(), 0, " words")),
          ("Avg. hashtags", fmt_num(p["hashtags"].mean(), 1)), ("With media", fmt_num(p["has_media"].mean() * 100, 0, "%"))])
    l, r = st.columns(2)
    with l:
        bar(common.counts_by_period(p["date"], "MS"), "period", "count", "Posts per month")
    with r:
        bar(activity.top_hashtags(sh, 12), "hashtag", "posts", "Top hashtags", horizontal=True)
    l, r = st.columns(2)
    with l:
        bar(common.by_weekday(p["date"], ctx.tz), "weekday", "count", "Posting day")
    with r:
        bar(common.by_hour(p["date"], ctx.tz), "hour", "count", f"Posting hour ({ctx.tz})")
    st.caption("Post reach and engagement come from the analytics export — see 📈 Content performance.")
    table(p[["date", "words", "hashtags", "has_media", "text", "link"]].sort_values("date", ascending=False),
          column_config={"link": st.column_config.LinkColumn("Post"),
                         "date": st.column_config.DatetimeColumn(format="DD MMM YYYY")})


def engagement(ctx) -> None:
    """Section 'Engagement you give' of the 📣 Activity page."""
    re_, co, rp = (ctx.period(ctx.get("reactions"), "date"), ctx.period(ctx.get("comments"), "date"),
                   ctx.period(ctx.get("reposts"), "date"))
    if re_.empty and co.empty and rp.empty:
        return empty("Reactions / Comments / Reposts not loaded or none in this period.")
    cs = activity.comment_stats(co)
    kpis([("Reactions", fmt_num(len(re_))), ("Comments", fmt_num(cs["count"])),
          ("Avg. comment length", fmt_num(cs["avg_words"], 0, " words")), ("Reposts", fmt_num(len(rp)))])
    l, r = st.columns(2)
    with l:
        donut(re_["type"].fillna("Other").str.title().value_counts().rename_axis("reaction").reset_index(name="n"),
              "reaction", "n", "Reactions you give")
    with r:
        bar(common.counts_by_period(co["date"], "MS"), "period", "count", "Comments per month")


def searches(ctx) -> None:
    """Section 'Searches' of the 📣 Activity page."""
    s = ctx.period(ctx.get("search_queries"), "time")
    if s.empty:
        return empty("SearchQueries.csv not loaded or no searches in this period.")
    stats = activity.search_stats(s, ctx.cfg.get("search_stopwords", []))
    per_day = s["time"].dt.normalize().value_counts()
    kpis([("Searches", fmt_num(stats["total"])), ("Unique searches", fmt_num(stats["unique"])),
          ("Busiest day", fmt_num(per_day.max())), ("Avg. per active day", fmt_num(per_day.mean(), 1))])
    l, r = st.columns(2)
    with l:
        donut(stats["categories"], "category", "searches", "Search themes")
    with r:
        bar(stats["top_words"].head(15), "word", "count", "Most used words", horizontal=True)
    bar(common.counts_by_period(s["time"], "MS"), "period", "count", "Searches per month")
    table(stats["top_queries"])


def saves(ctx) -> None:
    """Section 'Saves, polls & media' of the 📣 Activity page."""
    si, vo, md, ev = (ctx.period(ctx.get("saved_items"), "created_time"), ctx.period(ctx.get("votes"), "date"),
                      ctx.period(ctx.get("rich_media"), "date_time"), ctx.get("events"))
    kpis([("Saved posts", fmt_num(len(si))), ("Poll votes", fmt_num(len(vo))), ("Media uploads", fmt_num(len(md))),
          ("Events", fmt_num(len(ev)))])
    l, r = st.columns(2)
    with l:
        bar(common.counts_by_period(si["created_time"], "MS"), "period", "count", "Posts saved per month")
    with r:
        bar(common.counts_by_period(md["date_time"], "MS"), "period", "count", "Media uploads per month")
    if len(vo):
        bar(common.top_counts(vo["option_text"], 10, "answer"), "answer", "count", "Your poll answers", horizontal=True)
    if len(ev):
        table(ev[["event_name", "event_time", "status", "external_url"]],
              column_config={"external_url": st.column_config.LinkColumn("Link")})
