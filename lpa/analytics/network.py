"""Connections, invitations and follows."""
from __future__ import annotations

import pandas as pd

from ..config import classify_role, is_product_company
from .common import counts_by_period, cumulative


def prepare_connections(conn: pd.DataFrame, rules, product_list) -> pd.DataFrame:
    """Add name, role group, HR flag, product-company flag and year."""
    c = conn.copy()
    c["name"] = (c["first_name"].fillna("") + " " + c["last_name"].fillna("")).str.strip()
    c["company"] = c["company"].fillna("").astype(str).str.strip()
    c["position"] = c["position"].fillna("").astype(str).str.strip()
    c["role_group"] = c["position"].apply(lambda p: classify_role(p, rules))
    c["is_hr"] = c["role_group"].eq("HR / Recruiting")
    c["product_based"] = c["company"].apply(lambda x: is_product_company(x, product_list))
    c["year"] = pd.to_datetime(c["connected_on"], errors="coerce").dt.year
    return c


def growth(conn: pd.DataFrame, freq: str = "MS") -> pd.DataFrame:
    """New connections per period and the running total."""
    return cumulative(conn["connected_on"], freq)


def top_companies(conn: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    """Companies where most of your connections work."""
    s = conn["company"].fillna("").astype(str).str.strip()
    s = s[s != ""]
    return s.value_counts().head(n).rename_axis("company").reset_index(name="connections")


def concentration(conn: pd.DataFrame, top: int = 10) -> float | None:
    """Share (%) of connections (with a known company) who work at your top-N companies."""
    s = conn["company"].fillna("").astype(str).str.strip()
    s = s[s != ""]
    if s.empty:
        return None
    return round(s.value_counts().head(top).sum() / len(s) * 100, 1)


def data_completeness(conn: pd.DataFrame) -> dict:
    """How much of the connection list has company / position / email (LinkedIn may drop these)."""
    n = len(conn)
    if not n:
        return {}
    filled = lambda c: round((conn[c].fillna("").astype(str).str.strip() != "").mean() * 100, 1)
    return {"company": filled("company"), "position": filled("position"), "email": filled("email_address")}


def invitations_summary(inv: pd.DataFrame) -> dict:
    """Invitation counts: total, received, sent and with a personal note."""
    d = inv["direction"].fillna("").str.upper()
    return {"total": len(inv), "incoming": int((d == "INCOMING").sum()), "outgoing": int((d == "OUTGOING").sum()),
            "with_note": int(inv["message"].fillna("").str.strip().ne("").sum())}


def invitations_monthly(inv: pd.DataFrame) -> pd.DataFrame:
    """Invitations per month split into incoming and outgoing."""
    frames = []
    for direction in ("INCOMING", "OUTGOING"):
        sub = inv[inv["direction"].fillna("").str.upper() == direction]
        c = counts_by_period(sub["sent_at"], "MS")
        c["direction"] = direction.title()
        frames.append(c)
    return pd.concat(frames, ignore_index=True)


def follows_summary(member_follows: pd.DataFrame, company_follows: pd.DataFrame) -> dict:
    """People you follow / unfollowed and companies you follow."""
    st = member_follows["status"].fillna("").str.lower()
    return {"people_following": int((st == "active").sum()), "people_unfollowed": int((st == "unfollow").sum()),
            "companies_following": int(company_follows["organization"].notna().sum())}
