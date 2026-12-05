"""Account & security: logins, sign-in challenges, payments, contact details."""
from __future__ import annotations

import re

import pandas as pd

from ..utils import text

from .common import counts_by_period


def parse_user_agent(ua) -> dict:
    """Very small user-agent parser: device, OS, app/browser (no external dependency)."""
    s = text(ua)
    low = s.lower()
    if "linkedin" in low and ("ios" in low or "iphone" in low or "android" in low or "okhttp" in low):
        app = "LinkedIn app"
    elif "edg/" in low:
        app = "Edge"
    elif "chrome/" in low and "chromium" not in low:
        app = "Chrome"
    elif "firefox/" in low:
        app = "Firefox"
    elif "safari/" in low:
        app = "Safari"
    else:
        app = "Other" if s else "Unknown"
    if "android" in low:
        os_ = "Android"
    elif "iphone" in low or "ios" in low or "ipad" in low:
        os_ = "iOS"
    elif "windows" in low:
        os_ = "Windows"
    elif "mac os" in low or "macintosh" in low:
        os_ = "macOS"
    elif "linux" in low:
        os_ = "Linux"
    else:
        os_ = "Unknown"
    device = "Mobile" if os_ in ("Android", "iOS") or "mobile" in low else ("Desktop" if os_ != "Unknown" else "Unknown")
    return {"device": device, "os": os_, "app": app}


def logins(df: pd.DataFrame) -> pd.DataFrame:
    """Sign-ins with device, OS and app/browser parsed from the user agent."""
    ua = df["user_agent"].apply(parse_user_agent).apply(pd.Series) if len(df) else pd.DataFrame(columns=["device", "os", "app"])
    return pd.concat([df[["login_date", "login_type"]].reset_index(drop=True), ua.reset_index(drop=True)], axis=1)


def challenges(df: pd.DataFrame, home_countries: list[str]) -> dict:
    """Sign-in challenges by type and country; countries outside ``home_countries`` are flagged."""
    home = {c.strip().lower() for c in home_countries}
    country = df["country"].fillna("Unknown").astype(str)
    unusual_mask = ~country.str.lower().isin(home | {"unknown", ""})
    return {"total": int(len(df)),
            "by_type": df["challenge_type"].fillna("Unknown").str.replace("_", " ").str.title()
            .value_counts().rename_axis("type").reset_index(name="challenges"),
            "by_country": country.value_counts().rename_axis("country").reset_index(name="challenges"),
            "unusual": df[unusual_mask].assign(country=country[unusual_mask]),
            "monthly": counts_by_period(df["challenge_date"], "MS")}


def payments(rec: pd.DataFrame) -> dict:
    """Number of payments, total per currency and spend per product."""
    total = rec.groupby(rec["currency_code"].fillna("?"))["total_amount"].sum(min_count=1).dropna()
    return {"count": int(len(rec)), "total_by_currency": {k: round(float(v), 2) for k, v in total.items()},
            "by_product": rec.groupby(rec["description"].fillna("Other"))["total_amount"].sum().round(2)
            .rename_axis("product").reset_index(name="amount")}


def account_age_years(reg: pd.DataFrame, today=None) -> float | None:
    """Years since registration (None if the registration date is unknown)."""
    d = pd.to_datetime(reg["registered_at"], errors="coerce").dropna()
    if d.empty:
        return None
    today = pd.Timestamp(today or pd.Timestamp.today())
    return round((today - d.min()).days / 365.25, 1)


def privacy_checks(store_has, emails: pd.DataFrame, phones_count: int, challenges_df: pd.DataFrame,
                   home_countries: list[str]) -> list[tuple[str, str]]:
    """(level, text) items: ok / warn / info."""
    out = []
    if len(emails):
        conf = emails["confirmed"].fillna("").str.lower()
        unconf = int((conf != "yes").sum())
        out.append(("ok" if unconf == 0 else "warn", "All emails confirmed" if unconf == 0 else f"{unconf} unconfirmed email(s)"))
        out.append(("ok" if len(emails) >= 2 else "warn",
                    "Backup email on file" if len(emails) >= 2 else "Only one email - add a backup to avoid lock-out"))
    out.append(("ok" if phones_count else "warn",
                "Phone on file for recovery / 2-step verification" if phones_count else "No phone number on file"))
    types = challenges_df["challenge_type"].fillna("").str.upper()
    out.append(("ok" if types.str.contains("TWO_STEP").any() else "info",
                "Two-step verification has been used" if types.str.contains("TWO_STEP").any()
                else "No two-step verification events seen - consider enabling it"))
    home = {c.lower() for c in home_countries}
    foreign = challenges_df["country"].fillna("").str.lower()
    foreign = foreign[(foreign != "") & (foreign != "unknown") & ~foreign.isin(home)]
    if len(foreign):
        out.append(("warn", f"{len(foreign)} sign-in challenge(s) from outside your home country - review them"))
    if store_has("ad_targeting"):
        out.append(("info", "LinkedIn keeps an advertising profile about you - see 'How LinkedIn sees you'"))
    return out
