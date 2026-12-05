"""Message threads: who you talk to, what needs a reply, recruiter leads, reply speed."""
from __future__ import annotations

import re

import pandas as pd

from ..utils import text


def _norm(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip().str.lower().str.replace(r"\s+", " ", regex=True)


def who_am_i(msg: pd.DataFrame, profile_name: str = "") -> str:
    """Your sender name as used in messages (profile name if it appears, else the most frequent sender)."""
    senders = _norm(msg["from"])
    me = re.sub(r"\s+", " ", (profile_name or "").strip().lower())
    if me and senders.eq(me).any():
        return me
    s = senders[senders != ""]
    return s.mode().iloc[0] if not s.empty else me


def prepare(msg: pd.DataFrame, profile_name: str = "") -> pd.DataFrame:
    """Clean messages, flag mine, and compute my reply time to the previous message."""
    if msg.empty:
        return msg.assign(is_me=pd.Series(dtype=bool), reply_hours=pd.Series(dtype=float))
    m = msg.dropna(subset=["date"]).copy()
    me = who_am_i(m, profile_name)
    m["is_me"] = _norm(m["from"]).eq(me)
    m["content"] = m["content"].fillna("").astype(str).str.replace(r"<[^>]+>", " ", regex=True).str.strip()
    m["conversation_id"] = m["conversation_id"].fillna(m["from"].fillna("") + "|" + m["to"].fillna(""))
    m = m.sort_values("date").reset_index(drop=True)
    prev_me = m.groupby("conversation_id")["is_me"].shift()
    prev_date = m.groupby("conversation_id")["date"].shift()
    is_reply = m["is_me"] & prev_me.eq(False)
    m["reply_hours"] = ((m["date"] - prev_date).dt.total_seconds() / 3600).where(is_reply)
    return m


def threads(m: pd.DataFrame, recruiter_rx: re.Pattern, hr_names: set[str] = frozenset(), today=None) -> pd.DataFrame:
    """One row per conversation."""
    cols = ["conversation_id", "with", "messages", "sent", "received", "first", "last", "last_from_me",
            "folder", "replied", "recruiter", "days_since_last", "last_message"]
    if m.empty:
        return pd.DataFrame(columns=cols)
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    rows = []
    for cid, g in m.groupby("conversation_id", sort=False):
        others = g.loc[~g["is_me"], "from"].dropna()
        partner = others.mode().iloc[0] if not others.empty else (g["to"].dropna().iloc[0] if g["to"].notna().any() else "Unknown")
        their_words = " ".join((g.loc[~g["is_me"], "subject"].fillna("") + " " + g.loc[~g["is_me"], "content"].fillna("")).tolist())
        last = g.iloc[-1]
        rows.append({
            "conversation_id": cid, "with": text(partner, "Unknown"), "messages": len(g), "sent": int(g["is_me"].sum()),
            "received": int((~g["is_me"]).sum()), "first": g["date"].min(), "last": g["date"].max(),
            "last_from_me": bool(last["is_me"]), "folder": text(last.get("folder"), "INBOX"),
            "replied": bool(g["is_me"].any()),
            "recruiter": bool(recruiter_rx.search(their_words)) or str(partner).strip().lower() in hr_names,
            "last_message": str(last["content"])[:160],
        })
    t = pd.DataFrame(rows).sort_values("last", ascending=False).reset_index(drop=True)
    t["days_since_last"] = (today - t["last"].dt.normalize()).dt.days
    return t[cols]


def needs_reply(t: pd.DataFrame) -> pd.DataFrame:
    """Threads whose last message is from the other person (archived / spam excluded)."""
    if t.empty:
        return t
    return t[~t["last_from_me"] & ~t["folder"].str.upper().str.contains("SPAM|ARCHIV", regex=True)]


def summary(m: pd.DataFrame, t: pd.DataFrame) -> dict:
    """Headline counts for this area."""
    rh = pd.to_numeric(m.get("reply_hours", pd.Series(dtype=float)), errors="coerce").dropna()
    return {
        "conversations": len(t), "messages": len(m),
        "sent": int(m["is_me"].sum()) if len(m) else 0, "received": int((~m["is_me"]).sum()) if len(m) else 0,
        "reply_rate": round(t["replied"].mean() * 100, 1) if len(t) else None,
        "median_reply_hours": round(float(rh.median()), 1) if len(rh) else None,
        "recruiter_threads": int(t["recruiter"].sum()) if len(t) else 0,
        "attachments": int(m.get("attachments", pd.Series(dtype="string")).fillna("").str.strip().ne("").sum()),
    }


def top_contacts(t: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """People you exchange the most messages with."""
    if t.empty:
        return pd.DataFrame(columns=["with", "messages", "conversations", "last"])
    return (t.groupby("with").agg(messages=("messages", "sum"), conversations=("conversation_id", "count"),
                                  last=("last", "max")).sort_values("messages", ascending=False).head(n).reset_index())
