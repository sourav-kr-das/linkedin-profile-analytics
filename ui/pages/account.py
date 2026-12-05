"""🔒 Account & security: overview, sign-ins, security challenges, payments, contact details."""
from __future__ import annotations

import streamlit as st

from lpa.analytics import account, common
from lpa.security import mask_ip
from ..components import bar, donut, empty, fmt_num, hero, kpis, section, table
from . import run_sections


def render(ctx) -> None:
    """Draw the 🔒 Account & security page."""
    hero("🔒 Account & security", "Account age, sign-ins, security challenges, payments and a privacy check.")
    run_sections(ctx, {"Overview & privacy check": overview, "Sign-ins": signins, "Security challenges": challenges,
                       "Payments": payments, "Contact details": contacts}, "acc_sec")


def overview(ctx) -> None:
    """Section 'Overview & privacy check' of the 🔒 Account & security page."""
    reg = ctx.get("registration")
    ch = ctx.get("security_challenges")
    since = reg["registered_at"].min() if len(reg) else None
    kpis([("Member since", f"{since:%d %b %Y}" if since is not None and since == since else "—"),
          ("Account age", fmt_num(account.account_age_years(reg), 1, " yrs")),
          ("Sign-ins on record", fmt_num(len(ctx.get("logins")))), ("Security challenges", fmt_num(len(ch)))])
    subs = reg["subscription_types"].dropna()
    if len(subs):
        st.caption(f"Subscriptions: {subs.iloc[0]}")
    section("Privacy & security check")
    phones = len(ctx.get("phones")) + len(ctx.get("whatsapp"))
    for level, text in account.privacy_checks(ctx.has, ctx.get("emails"), phones, ch, ctx.cfg.get("home_countries", [])):
        st.markdown({"ok": "✅", "warn": "⚠️", "info": "ℹ️"}[level] + " " + text)


def signins(ctx) -> None:
    """Section 'Sign-ins' of the 🔒 Account & security page."""
    lg = ctx.period(ctx.get("logins"), "login_date")
    if lg.empty:
        return empty("Logins.csv not loaded or none in this period.")
    t = account.logins(lg)
    kpis([("Sign-ins", fmt_num(len(t))), ("Devices", fmt_num(t["device"].nunique())),
          ("Apps / browsers", fmt_num(t["app"].nunique())), ("Last sign-in", f"{t['login_date'].max():%d %b %Y}")])
    l, r = st.columns(2)
    with l:
        donut(t["device"].value_counts().rename_axis("device").reset_index(name="n"), "device", "n", "Device")
    with r:
        donut(t["app"].value_counts().rename_axis("app").reset_index(name="n"), "app", "n", "App / browser")
    shown = lg.assign(ip_address=lg["ip_address"].map(mask_ip) if not ctx.reveal else lg["ip_address"])
    table(shown[["login_date", "login_type", "ip_address", "user_agent"]].sort_values("login_date", ascending=False))


def challenges(ctx) -> None:
    """Section 'Security challenges' of the 🔒 Account & security page."""
    ch = ctx.period(ctx.get("security_challenges"), "challenge_date")
    if ch.empty:
        return empty("Security Challenges.csv not loaded or none in this period.")
    s = account.challenges(ch, ctx.cfg.get("home_countries", []))
    kpis([("Challenges", fmt_num(s["total"])), ("Countries", fmt_num(len(s["by_country"]))),
          ("Outside home country", fmt_num(len(s["unusual"]))), ("Two-step verifications",
                                                                   fmt_num(ch["challenge_type"].fillna("").str.contains("TWO_STEP").sum()))])
    l, r = st.columns(2)
    with l:
        bar(s["by_type"], "type", "challenges", "By challenge type", horizontal=True)
    with r:
        bar(s["by_country"], "country", "challenges", "By country", horizontal=True)
    bar(s["monthly"], "period", "count", "Challenges per month")
    if len(s["unusual"]):
        section("⚠️ Challenges outside your home country", "If you didn't travel then, change your password and review sessions.")
        u = s["unusual"].assign(ip_address=s["unusual"]["ip_address"].map(mask_ip) if not ctx.reveal else s["unusual"]["ip_address"])
        table(u[["challenge_date", "country", "challenge_type", "ip_address"]])


def payments(ctx) -> None:
    """Section 'Payments' of the 🔒 Account & security page."""
    rc = ctx.get("receipts")
    if rc.empty:
        return empty("Receipts_v2.csv not loaded.")
    p = account.payments(rc)
    kpis([("Payments", fmt_num(p["count"]))] + [(f"Total ({cur})", fmt_num(v, 2)) for cur, v in p["total_by_currency"].items()], per_row=4)
    bar(p["by_product"], "product", "amount", "Spend by product", horizontal=True)
    table(rc[["transaction_made_at", "description", "payment_method_type", "total_amount", "currency_code", "invoice_number"]],
          sensitive=["invoice_number"], reveal=ctx.reveal)


def contacts(ctx) -> None:
    """Section 'Contact details' of the 🔒 Account & security page."""
    em, ph, wa = ctx.get("emails"), ctx.get("phones"), ctx.get("whatsapp")
    if em.empty and ph.empty and wa.empty:
        return empty("Email Addresses / PhoneNumbers files not loaded.")
    st.caption("Masked by default. Turn on **Show personal details** in 🛠️ Settings › Privacy to reveal.")
    if len(em):
        section("Email addresses")
        table(em[["email_address", "confirmed", "primary"]], sensitive=["email_address"], reveal=ctx.reveal)
    if len(ph) or len(wa):
        section("Phone numbers")
        import pandas as pd
        nums = pd.concat([ph[["number", "type"]].assign(source="LinkedIn"),
                          wa[["number"]].assign(type="WhatsApp", source="WhatsApp")])
        table(nums, sensitive=["number"], reveal=ctx.reveal)
