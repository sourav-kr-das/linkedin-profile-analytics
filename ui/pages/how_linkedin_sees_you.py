"""🧠 How LinkedIn sees you: ad profile, inferences, topic expertise, ads clicked, ads seen elsewhere."""
from __future__ import annotations

import streamlit as st

from lpa.analytics import ads, profile
from ..components import bar, empty, fmt_num, hero, insight, kpis, picker, section, table
from . import run_sections


def render(ctx) -> None:
    """Draw the 🧠 How LinkedIn sees you page."""
    hero("🧠 How LinkedIn sees you", "What LinkedIn infers about you and uses for ads — and how that matches your profile.")
    run_sections(ctx, {"Ad profile": ad_profile, "Inferences": inferences, "Ads you clicked": clicked,
                       "Ads outside LinkedIn": offsite}, "ads_sec")
    st.caption("You can review these in LinkedIn: Settings & Privacy → Advertising data.")


def ad_profile(ctx) -> None:
    """Section 'Ad profile' of the 🧠 How LinkedIn sees you page."""
    prof = ads.ad_profile(ctx.get("ad_targeting"))
    if not prof:
        return empty("Ad_Targeting.csv not loaded.")
    sizes = ads.ad_profile_sizes(prof)
    kpis([("Attribute categories", fmt_num(len(prof))), ("Values in total", fmt_num(sizes["values"].sum()))], per_row=4)
    bar(sizes.head(20), "category", "values", "How much LinkedIn knows per category", horizontal=True, height=480)
    cat = picker("Category", list(prof), "ad_cat")
    vals = prof[cat]
    if "skill" in cat.lower():
        mine = {a for s in profile.skill_list(ctx.get("skills")) for a in profile.skill_aliases(s)}
        import pandas as pd
        t = pd.DataFrame({"value": vals, "in_your_skills": [bool(profile.skill_aliases(v) & mine) for v in vals]})
        missing = t[~t["in_your_skills"]]["value"].tolist()
        if missing:
            insight(f"LinkedIn associates **{len(missing)}** skills with you that aren't on your profile, e.g. "
                    + ", ".join(missing[:6]) + ".")
        table(t)
    else:
        st.markdown(" ".join(f"`{v}`" for v in vals))


def inferences(ctx) -> None:
    """Section 'Inferences' of the 🧠 How LinkedIn sees you page."""
    inf, top = ctx.get("inferences"), ctx.get("topical_inferences")
    if inf.empty and top.empty:
        return empty("Inferences files not loaded.")
    if len(inf):
        section("Inferences about you")
        table(ads.inference_table(inf))
    if len(top):
        section("Topic expertise (LinkedIn's estimate)")
        table(top[["topic", "value", "score_type", "type"]])


def clicked(ctx) -> None:
    """Section 'Ads you clicked' of the 🧠 How LinkedIn sees you page."""
    c = ctx.period(ctx.get("ads_clicked"), "ad_clicked_date")
    if c.empty:
        return empty("Ads Clicked.csv not loaded or none in this period.")
    s = ads.ads_clicked_summary(c)
    kpis([("Ad clicks", fmt_num(s["clicks"])), ("Months with clicks", fmt_num((s["monthly"]["count"] > 0).sum()))], per_row=4)
    bar(s["monthly"], "period", "count", "Ad clicks per month")
    bar(s["top"], "ad", "clicks", "Most clicked ads (title / id)", horizontal=True)


def offsite(ctx) -> None:
    """Section 'Ads outside LinkedIn' of the 🧠 How LinkedIn sees you page."""
    l = ctx.period(ctx.get("lan_ads"), "date")
    if l.empty:
        return empty("LAN Ads Engagement.csv not loaded or none in this period.")
    s = ads.offsite_ads(l)
    kpis([("Impressions", fmt_num(s["impressions"])), ("Clicks", fmt_num(s["clicks"])),
          ("Click-through rate", fmt_num(s["ctr"], 2, "%"))], per_row=4)
    bar(s["by_site"], "site", "events", "Where LinkedIn showed you ads", horizontal=True)
