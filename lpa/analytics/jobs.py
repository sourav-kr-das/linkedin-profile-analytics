"""Job search: applications, saved jobs, alerts, preferences, screening answers."""
from __future__ import annotations

import re

import pandas as pd

from ..utils import text

from ..config import is_product_company


def applications(apps: pd.DataFrame, conn: pd.DataFrame | None, product_list) -> pd.DataFrame:
    """Applications with product-company flag and how many (HR) connections you have there."""
    t = pd.DataFrame({"applied": apps["application_date"], "company": apps["company_name"],
                      "job_title": apps["job_title"], "resume": apps["resume_name"], "link": apps["job_url"]})
    t["product_based"] = t["company"].apply(lambda c: is_product_company(c, product_list))
    if conn is not None and not conn.empty:
        comp = conn["company"].fillna("").str.lower()
        counts = comp.value_counts()
        hr = conn.loc[conn.get("is_hr", pd.Series(False, index=conn.index)), "company"].fillna("").str.lower().value_counts()
        key = t["company"].fillna("").str.lower()
        t["connections_there"] = key.map(counts).fillna(0).astype(int)
        t["hr_connections_there"] = key.map(hr).fillna(0).astype(int)
    return t.sort_values("applied", ascending=False, na_position="last").reset_index(drop=True)


def job_id(urls: pd.Series) -> pd.Series:
    """LinkedIn job id from a job URL (falls back to the URL without query string)."""
    u = urls.dropna().astype(str)
    ids = u.str.extract(r"(\d{6,})", expand=False)
    return ids.fillna(u.str.split("?").str[0].str.lower())


def saved_vs_applied(saved: pd.DataFrame, apps: pd.DataFrame) -> dict:
    """How many saved jobs you went on to apply for (matched by job id)."""
    s_urls = set(job_id(saved["job_url"]))
    a_urls = set(job_id(apps["job_url"]))
    both = s_urls & a_urls
    return {"saved": len(s_urls), "applied": len(a_urls), "saved_and_applied": len(both),
            "conversion": round(len(both) / len(s_urls) * 100, 1) if s_urls else None}


_KW = re.compile(r"keywords=([^,}]*)")
_FREQ = re.compile(r"frequency=(\w+)")
_CHANNELS = re.compile(r"channels=\[([^\]]*)\]")


def parse_alerts(alerts: pd.DataFrame) -> pd.DataFrame:
    """Readable job-alert list from LinkedIn's internal parameter strings."""
    rows = []
    for _, r in alerts.iterrows():
        q, p = text(r.get("query_context")), text(r.get("alert_parameters"))
        kw = (_KW.search(q).group(1).strip() if _KW.search(q) else "") or "(any)"
        workplace = []
        if "workplaceType:2" in q:
            workplace.append("Remote")
        if "workplaceType:3" in q:
            workplace.append("Hybrid")
        if "workplaceType:1" in q:
            workplace.append("On-site")
        rows.append({"keywords": kw,
                     "frequency": (_FREQ.search(p).group(1).title() if _FREQ.search(p) else ""),
                     "channels": (_CHANNELS.search(p).group(1).replace("_", " ").title() if _CHANNELS.search(p) else ""),
                     "workplace": ", ".join(workplace) or "Any",
                     "recent_only": "timePostedRanges" in q})
    return pd.DataFrame(rows, columns=["keywords", "frequency", "channels", "workplace", "recent_only"])


def preferences(prefs: pd.DataFrame, hide=("phone_number",)) -> dict:
    """Non-empty job-seeker preference fields as {label: value}."""
    if prefs.empty:
        return {}
    r = prefs.iloc[0]
    out = {}
    for c in prefs.columns:
        v = r[c]
        if c in hide or v is None or (not isinstance(v, str) and pd.isna(v)) or str(v).strip() == "":
            continue
        out[c.replace("_", " ").capitalize()] = str(v).replace(" | ", ", ").replace("_", " ")
    return out


QUESTION_TOPICS = [
    ("Experience (years)", r"years of (work )?experience|how many years"),
    ("Salary / CTC", r"ctc|salary|compensation|expected pay|current pay"),
    ("Notice / start date", r"notice|start immediately|join|availability"),
    ("Location / relocation", r"city|location|relocat|commut|onsite|on-site|hybrid|remote"),
    ("Language", r"english|language|proficien"),
    ("Eligibility", r"authori|visa|sponsor|license|background|degree|bachelor"),
]


def question_topics(answers: pd.DataFrame) -> pd.DataFrame:
    """Screening questions grouped by topic (experience, salary, notice, location, ...)."""
    q = answers["question"].fillna("").astype(str)

    def topic(text):
        """Topic label for one question text."""
        for label, pat in QUESTION_TOPICS:
            if re.search(pat, text, re.I):
                return label
        return "Other"
    t = q.apply(topic)
    return t.value_counts().rename_axis("topic").reset_index(name="questions")
