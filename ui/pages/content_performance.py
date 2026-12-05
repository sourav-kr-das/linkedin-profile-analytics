"""📈 Content performance (from LinkedIn's analytics .xlsx export)."""
from __future__ import annotations

import plotly.express as px
import streamlit as st

from lpa.analytics import content
from ..components import bar, chart, empty, fmt_num, hero, kpis, picker, table
from . import run_sections

HOW = ("Profile → Analytics → Show all → Content analytics → choose a period → Export. "
       "Upload the .xlsx; monthly exports are merged into one history.")


def render(ctx) -> None:
    """Draw the 📈 Content performance (from LinkedIn's analytics .xlsx export). page."""
    hero("📈 Content performance", "Impressions, engagement, followers and audience from the analytics export.")
    if not any(ctx.has(k) for k in ("analytics_daily", "analytics_posts", "analytics_followers", "analytics_demographics")):
        return empty("No analytics export loaded yet. " + HOW)
    run_sections(ctx, {"Performance": performance, "Top posts": top_posts, "Followers": followers,
                       "Audience": audience}, "cp_sec")


def performance(ctx) -> None:
    """Section 'Performance' of the 📈 Content performance (from LinkedIn's analytics .xlsx export). page."""
    d = ctx.period(ctx.get("analytics_daily"), "date")
    if d.empty:
        return empty("No daily numbers for this period.")
    t = content.period_totals(d)
    kpis([("Impressions", fmt_num(t["impressions"])), ("Engagements", fmt_num(t["engagements"])),
          ("Engagement rate", fmt_num(t["engagement_rate"], 2, "%")), ("Days covered", fmt_num(t["days"]))])
    w = content.weekly(d)
    metric = picker("Metric", ["impressions", "engagements", "engagement_rate"], "cp_metric")
    bar(w, "date", metric, f"Weekly {metric.replace('_', ' ')}")


def top_posts(ctx) -> None:
    """Section 'Top posts' of the 📈 Content performance (from LinkedIn's analytics .xlsx export). page."""
    p = content.posts_ranked(ctx.period(ctx.get("analytics_posts"), "post_publish_date"))
    if p.empty:
        return empty("No top-post data for this period.")
    labels = [f"#{i + 1} · {r.post_publish_date:%d %b %Y}" if r.post_publish_date == r.post_publish_date else f"#{i + 1}"
              for i, r in p.iterrows()]
    pick = picker("Select a post", labels, "cp_post")
    r = p.iloc[labels.index(pick)]
    avg = p[["impressions", "engagements", "engagement_rate"]].mean()
    kpis([("Impressions", fmt_num(r["impressions"]), _vs(r["impressions"], avg["impressions"])),
          ("Engagements", fmt_num(r["engagements"]), _vs(r["engagements"], avg["engagements"])),
          ("Engagement rate", fmt_num(r["engagement_rate"], 2, "%")), ("Rank", f"{labels.index(pick) + 1} of {len(p)}")])
    if isinstance(r["post_url"], str):
        st.link_button("Open post on LinkedIn ↗", r["post_url"])
    table(p, column_config={"post_url": st.column_config.LinkColumn("Post")})


def _vs(v, avg):
    try:
        return f"{(v - avg) / avg * 100:+.0f}% vs your avg" if avg else None
    except TypeError:
        return None


def followers(ctx) -> None:
    """Section 'Followers' of the 📈 Content performance (from LinkedIn's analytics .xlsx export). page."""
    f = ctx.period(ctx.get("analytics_followers"), "date")
    total = ctx.store.analytics_meta.get("total_followers")
    if f.empty and total is None:
        return empty("No follower data in the analytics export.")
    kpis([("Total followers", fmt_num(total)), ("New in period", fmt_num(f["new_followers"].sum())),
          ("Avg per day", fmt_num(f["new_followers"].mean(), 1)),
          ("Best day", fmt_num(f["new_followers"].max()))])
    m = f.set_index("date")["new_followers"].resample("MS").sum().reset_index() if len(f) else f
    bar(m, "date", "new_followers", "New followers per month")


def audience(ctx) -> None:
    """Section 'Audience' of the 📈 Content performance (from LinkedIn's analytics .xlsx export). page."""
    d = ctx.get("analytics_demographics")
    if d.empty:
        return empty("No audience (DEMOGRAPHICS) sheet in the export.")
    cats = list(dict.fromkeys(d["category"].dropna()))
    cat = picker("Breakdown by", cats, "cp_cat")
    sub = d[d["category"] == cat].sort_values("percentage")
    bar(sub, "value", "percentage", f"Audience by {str(cat).lower()} (%)", horizontal=True, height=max(300, 28 * len(sub)))
    st.caption("LinkedIn lists only the top values per category, so percentages don't add up to 100%.")
