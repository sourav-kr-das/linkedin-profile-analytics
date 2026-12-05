"""Plain-language findings that combine several files. Each is computed independently and
skipped silently if its data is missing, so one missing file never hides the others."""
from __future__ import annotations

import pandas as pd

from lpa.analytics import account, activity, common, jobs, messages, network, profile


def collect(ctx) -> list[tuple[str, bool]]:
    """All cross-file insights; each one is skipped silently if its data is missing."""
    out: list[tuple[str, bool]] = []
    for fn in (_resume_gap, _needs_reply, _network, _saved_jobs, _posting, _searches, _security, _certs):
        try:
            out += fn(ctx)
        except Exception:  # noqa: BLE001 - an insight that fails is simply not shown
            continue
    return out


def _resume_gap(ctx):
    text = " ".join(ctx.get("resume")["private_identity_asset_raw_text"].dropna().astype(str))
    sk = profile.skill_list(ctx.get("skills"))
    if not text or not sk:
        return []
    r = profile.resume_vs_profile(text, sk, ctx.cfg.get("skill_vocabulary", []))
    if r["resume_only"]:
        return [(f"🧩 Your resume mentions **{', '.join(r['resume_only'][:6])}** but your Skills section doesn't. "
                 "Adding them helps recruiter searches find you.", False)]
    return []


def _needs_reply(ctx):
    m = ctx.memo("msg", lambda: messages.prepare(ctx.get("messages"), profile.profile_card(ctx.get("profile")).get("name", "")))
    t = ctx.memo("threads", lambda: messages.threads(m, ctx.recruiter_rx))
    nr = messages.needs_reply(t)
    nr = nr[nr["days_since_last"] <= 90] if len(nr) else nr
    if len(nr):
        rec = int(nr["recruiter"].sum())
        return [(f"💬 **{len(nr)}** conversations from the last 90 days end with the other person's message"
                 + (f", **{rec}** of them recruiter / job related." if rec else "."), rec > 0)]
    return []


def _network(ctx):
    c = ctx.memo("conn", lambda: network.prepare_connections(ctx.get("connections"), ctx.rules, ctx.products))
    if c.empty:
        return []
    out = []
    conc = network.concentration(c)
    if conc is not None:
        top = network.top_companies(c, 1)
        out.append((f"🏢 **{conc}%** of your connections work at just 10 companies"
                    + (f" (most at **{top.iloc[0]['company']}**)." if len(top) else "."), False))
    hr = int((c["is_hr"] & c["product_based"]).sum())
    out.append((f"🎯 You have **{int(c['is_hr'].sum())}** HR / recruiter connections, **{hr}** at product companies.", False))
    return out


def _saved_jobs(ctx):
    r = jobs.saved_vs_applied(ctx.get("saved_jobs"), ctx.get("applications"))
    if r["saved"] >= 5:
        return [(f"🔖 You saved **{r['saved']}** jobs and applied to **{r['saved_and_applied']}** of them "
                 f"({r['conversion']}%). Saved jobs are a ready shortlist.", r["conversion"] is not None and r["conversion"] < 10)]
    return []


def _posting(ctx):
    sh = ctx.get("shares")
    if len(sh) < 5:
        return []
    wd = common.by_weekday(sh["date"], ctx.tz)
    best = wd.sort_values("count", ascending=False).iloc[0]
    tags = activity.top_hashtags(sh, 3)
    txt = f"✍️ You post most on **{best['weekday']}**"
    if len(tags):
        txt += ", and your top hashtags are **" + ", ".join("#" + t for t in tags["hashtag"]) + "**"
    return [(txt + ".", False)]


def _searches(ctx):
    s = ctx.get("search_queries")
    if len(s) < 20:
        return []
    st = activity.search_stats(s, ctx.cfg.get("search_stopwords", []))
    top = st["categories"].iloc[0]
    return [(f"🔎 **{st['total']:,}** searches; the biggest theme is **{top['category']}** ({top['searches']:,}).", False)]


def _security(ctx):
    ch = account.challenges(ctx.get("security_challenges"), ctx.cfg.get("home_countries", []))
    if len(ch["unusual"]):
        cs = ", ".join(sorted(ch["unusual"]["country"].unique()))
        return [(f"🛡️ **{len(ch['unusual'])}** sign-in challenge(s) came from outside your home country ({cs}). "
                 "Check 🔒 Account & security.", True)]
    return []


def _certs(ctx):
    c = profile.certification_status(ctx.get("certifications"), warn_days=ctx.cfg.get("cert_expiry_warning_days", 90))
    bad = c[c["status"].isin(["Expired", "Expiring soon"])]
    if len(bad):
        return [(f"🏅 **{len(bad)}** certification(s) expired or expiring soon: " + ", ".join(bad["certification"].astype(str)[:3]) + ".", True)]
    return []
