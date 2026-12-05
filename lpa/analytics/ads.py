"""How LinkedIn sees you: ad targeting profile, inferences, ads clicked, ads seen elsewhere."""
from __future__ import annotations

import re

import pandas as pd

from .common import counts_by_period


def ad_profile(ad: pd.DataFrame) -> dict[str, list[str]]:
    """Category -> values. Columns with the same meaning (Job Titles, Job Titles.1 …) are combined."""
    if ad.empty:
        return {}
    out: dict[str, list[str]] = {}
    for c in ad.columns:
        label = re.sub(r"(_x)+$|_\d+$", "", c).replace("_", " ").strip().capitalize()
        vals = [x.strip() for v in ad[c].dropna().astype(str) for x in v.split(";") if x.strip()]
        if vals:
            out.setdefault(label, [])
            out[label] = list(dict.fromkeys(out[label] + vals))
    return out


def ad_profile_sizes(profile: dict[str, list[str]]) -> pd.DataFrame:
    """How many values LinkedIn holds per ad-targeting category."""
    return (pd.DataFrame({"category": list(profile), "values": [len(v) for v in profile.values()]})
            .sort_values("values", ascending=False).reset_index(drop=True))


def ads_clicked_summary(clicks: pd.DataFrame) -> dict:
    """Ad clicks: total, per month and most clicked ads."""
    return {"clicks": int(len(clicks)),
            "monthly": counts_by_period(clicks["ad_clicked_date"], "MS"),
            "top": clicks["ad_title_id"].dropna().astype(str).str.strip()
            .replace("", pd.NA).dropna().value_counts().head(10).rename_axis("ad").reset_index(name="clicks")}


def offsite_ads(lan: pd.DataFrame) -> dict:
    """Ads seen outside LinkedIn: impressions, clicks, click-through rate, top sites."""
    a = lan["action"].fillna("").str.lower()
    imp, clk = int((a == "impression").sum()), int((a == "click").sum())
    by_site = lan.groupby(lan["page_app"].fillna("Unknown"))["action"].count().sort_values(ascending=False)
    return {"impressions": imp, "clicks": clk, "ctr": round(clk / imp * 100, 2) if imp else None,
            "by_site": by_site.head(10).rename_axis("site").reset_index(name="events")}


def inference_table(inf: pd.DataFrame) -> pd.DataFrame:
    """Readable table of LinkedIn's inferences, with whether each one applies."""
    t = pd.DataFrame({"category": inf["category"], "inference": inf["type_of_inference"],
                      "value": inf["inference"], "based_on": inf["description"]})
    t["applies"] = t["value"].fillna("").str.lower().isin(["true", "yes"]) | ~t["value"].fillna("").str.lower().isin(
        ["false", "no", ""])
    return t
