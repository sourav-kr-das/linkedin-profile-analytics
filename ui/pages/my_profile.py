"""🪪 My profile: summary & checklist, career, skills vs resume, credentials, projects."""
from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from lpa.analytics import profile
from lpa.utils import text
from ..components import bar, chart, empty, fmt_num, hero, insight, kpis, section, table
from . import run_sections


def render(ctx) -> None:
    """Draw the 🪪 My profile page."""
    hero("🪪 My profile", "How your profile looks to recruiters, and what to improve.")
    run_sections(ctx, {
        "Summary & checklist": summary, "Career": career, "Skills & resume": skills,
        "Credentials & verification": credentials, "Projects & languages": projects,
    }, "prof_sec")


def _counts(ctx) -> dict:
    return {k: len(ctx.get(k)) for k in ("education", "certifications", "projects", "languages",
                                         "verifications", "recommendations")}


def summary(ctx) -> None:
    """Section 'Summary & checklist' of the 🪪 My profile page."""
    card = profile.profile_card(ctx.get("profile"))
    if not card:
        return empty("Profile.csv not loaded.")
    car = profile.career(ctx.get("positions"), ctx.get("education"))
    skills_ = profile.skill_list(ctx.get("skills"))
    items = profile.checklist(card, car, skills_, _counts(ctx), ctx.cfg.get("checklist", {}))
    score = round(sum(d for _, d, _ in items) / len(items) * 100) if items else 0
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown(f"### {card['name']}")
        st.markdown(f"**{card['headline']}**")
        st.caption(" · ".join(x for x in [card["industry"], card["location"]] if x))
        kpis([("Headline (chars)", fmt_num(len(card['headline']))), ("About (chars)", fmt_num(len(card['summary']))),
              ("Skills", fmt_num(len(skills_))), ("Endorsements", fmt_num(len(ctx.get("endorsements"))))], per_row=4)
        if card["summary"]:
            with st.expander("About", expanded=False):
                st.write(card["summary"])
        ver = ctx.get("verifications")
        if len(ver):
            section("Verifications")
            for _, r in ver.iterrows():
                org = text(r["organization_name"]) if text(r["organization_name"], "N/A") != "N/A" else ""
                when = f"{r['verified_date']:%b %Y}" if not _na(r["verified_date"]) else ""
                st.markdown(f"✅ **{r['verification_type']}** {('· ' + org) if org else ''} {('· ' + when) if when else ''}")
    with right:
        fig = go.Figure(go.Indicator(mode="gauge+number", value=score, number={"suffix": "%"},
                                     gauge={"axis": {"range": [0, 100]}, "bar": {"color": "#0A66C2"}}))
        fig.update_layout(title="Profile checklist")
        chart(fig, 230, legend=False)
        st.caption("This app's own checklist (thresholds in 🛠️ Settings), not LinkedIn's official score.")
        for item, done, fix in items:
            st.markdown(f"{'✅' if done else '⬜'} {item}" + ("" if done else f"  \n<span class='lpa-muted'>👉 {fix}</span>"),
                        unsafe_allow_html=True)


def _na(v) -> bool:
    import pandas as pd
    return v is None or v is pd.NaT or (isinstance(v, float) and pd.isna(v)) or pd.isna(v)


def career(ctx) -> None:
    """Section 'Career' of the 🪪 My profile page."""
    car = profile.career(ctx.get("positions"), ctx.get("education"))
    if car.empty:
        return empty("Positions.csv / Education.csv not loaded.")
    w = car[car["type"] == "Work"]
    kpis([("Experience", fmt_num(profile.total_experience_years(car), 1, " yrs")),
          ("Companies", fmt_num(w["organisation"].nunique())), ("Roles", fmt_num(len(w))),
          ("Avg. time per role", fmt_num(w["years"].mean(), 1, " yrs"))])
    t = car.dropna(subset=["start"]).assign(label=lambda d: d["title"] + " · " + d["organisation"])
    if len(t):
        fig = px.timeline(t, x_start="start", x_end="end_for_chart", y="label", color="type", title="Career timeline")
        fig.update_yaxes(autorange="reversed", title=None)
        chart(fig, max(260, 52 * len(t)))
    for _, r in car.iterrows():
        start = f"{r['start']:%b %Y}" if not _na(r["start"]) else "?"
        end = "Present" if r["current"] else (f"{r['end']:%b %Y}" if not _na(r["end"]) else "?")
        with st.expander(f"{'💼' if r['type'] == 'Work' else '🎓'} {r['title']} · {r['organisation']}  ({start} – {end})"):
            st.write(text(r["description"], "_No description_"))


def skills(ctx) -> None:
    """Section 'Skills & resume' of the 🪪 My profile page."""
    sk = profile.skill_list(ctx.get("skills"))
    if not sk:
        return empty("Skills.csv not loaded.")
    en = profile.endorsement_counts(ctx.get("endorsements"))
    resume = " ".join(ctx.get("resume")["private_identity_asset_raw_text"].dropna().astype(str))
    r = profile.resume_vs_profile(resume, sk, ctx.cfg.get("skill_vocabulary", []))
    kpis([("Skills on profile", fmt_num(len(sk))), ("Endorsed skills", fmt_num(len(en))),
          ("In resume and profile", fmt_num(len(r["in_both"])) if resume else "—"),
          ("In resume only", fmt_num(len(r["resume_only"])) if resume else "—")])
    if resume:
        section("Resume vs profile", "Compares the resume LinkedIn stores for you with your Skills section.")
        if r["resume_only"]:
            insight("**Add to your Skills section:** " + ", ".join(r["resume_only"]))
        c1, c2 = st.columns(2)
        c1.markdown("**✅ On both**  \n" + (", ".join(r["in_both"]) or "—"))
        c2.markdown("**On profile only**  \n" + (", ".join(r["profile_only"][:40]) or "—"))
    else:
        st.caption("No resume text found (Private_identity_asset.csv), so the resume comparison is skipped.")
    if len(en):
        bar(en.head(15), "skill", "endorsements", "Endorsements by skill", horizontal=True)
    section("Skill-gap check for a target role")
    roles = list(ctx.cfg.get("target_roles", {}))
    if not roles:
        return empty("Add target roles in 🛠️ Settings › Rules.")
    role = st.selectbox("Target role", roles, key="gap_role")
    wanted = ctx.cfg["target_roles"].get(role, [])
    profile_words = " ".join([resume, " ".join(sk), profile.profile_card(ctx.get("profile")).get("summary", "")])
    rows = []
    for w_ in wanted:
        if any(a in {x for s in sk for x in profile.skill_aliases(s)} for a in profile.skill_aliases(w_)):
            status = "✅ In Skills"
        elif any(profile.has_term(profile_words, a) for a in profile.skill_aliases(w_)):
            status = "🟡 Mentioned, not in Skills"
        else:
            status = "❌ Missing"
        rows.append({"skill": w_, "status": status})
    import pandas as pd
    gap = pd.DataFrame(rows)
    if len(gap):
        match = (gap["status"] == "✅ In Skills").mean() * 100
        st.progress(int(match), text=f"Match for {role}: {match:.0f}%")
        table(gap)


def credentials(ctx) -> None:
    """Section 'Credentials & verification' of the 🪪 My profile page."""
    c = profile.certification_status(ctx.get("certifications"), warn_days=ctx.cfg.get("cert_expiry_warning_days", 90))
    co = ctx.get("courses")
    kpis([("Certifications", fmt_num(len(c))), ("Valid", fmt_num((c["status"].isin(["Valid", "No expiry"])).sum())),
          ("Expired / expiring", fmt_num((c["status"].isin(["Expired", "Expiring soon"])).sum())),
          ("Courses (education)", fmt_num(len(co)))])
    import streamlit as st
    if len(c):
        table(c, column_config={"link": st.column_config.LinkColumn("Link"),
                                "issued": st.column_config.DateColumn(format="MMM YYYY"),
                                "expires": st.column_config.DateColumn(format="MMM YYYY")})
    if len(co):
        section("Courses")
        table(co[["name", "number"]])


def projects(ctx) -> None:
    """Section 'Projects & languages' of the 🪪 My profile page."""
    pr, la = ctx.get("projects"), ctx.get("languages")
    if pr.empty and la.empty:
        return empty("Projects.csv / Languages.csv not loaded.")
    if len(pr):
        section(f"Projects ({len(pr)})")
        for _, r in pr.iterrows():
            with st.expander(text(r["title"], "Project")):
                st.write(text(r["description"], "_No description_"))
    if len(la):
        section("Languages")
        table(la[["name", "proficiency"]])
