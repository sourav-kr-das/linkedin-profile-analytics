"""Sidebar: brand, page menu, period dropdown, data status and the 'Add / manage data' popover."""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from . import auth, data
from .context import PERIODS

PAGES = [
    "🏠 Overview", "🪪 My profile", "👥 Network", "💬 Messages", "💼 Job search", "📣 Activity",
    "📈 Content performance", "🎓 Learning", "🧠 How LinkedIn sees you", "🔒 Account & security",
    "🩺 Data health", "🗂️ Data explorer", "🛠️ Settings",
]

GROUPS = {   # status chips: label -> datasets that light it up
    "Profile": ("profile", "positions", "skills"), "Network": ("connections",), "Messages": ("messages",),
    "Jobs": ("applications", "saved_jobs"), "Activity": ("shares", "comments", "reactions"),
    "Analytics": ("analytics_daily", "analytics_posts"), "Learning": ("learning",),
    "Account": ("logins", "registration"),
}


def render(vault, key, store, paths) -> tuple[str, str]:
    """Draw the sidebar. Returns (page, period label)."""
    with st.sidebar:
        st.markdown("<div class='sb-brand'><div class='sb-logo'>in</div><div><div class='sb-title'>Profile Analytics"
                    "</div><div class='sb-sub'>Personal LinkedIn insights</div></div></div>", unsafe_allow_html=True)
        st.markdown("<div class='sb-label'>Menu</div>", unsafe_allow_html=True)
        page = st.radio("Menu", PAGES, label_visibility="collapsed", key="nav_page")

        st.markdown("<div class='sb-label'>Period</div>", unsafe_allow_html=True)
        years = _years(store)
        period = st.selectbox("Period", PERIODS + years, key="period", label_visibility="collapsed",
                              help="Applies to every time-based statistic.")

        st.markdown("<div class='sb-label'>Data</div>", unsafe_allow_html=True)
        _status_card(vault, key, store)
        with st.popover("📂  Add / manage data", width="stretch"):
            _data_panel(vault, key, paths)
        c1, c2 = st.columns(2)
        if c1.button("🔒 Lock", width="stretch", help="Forget the key and decrypted data now"):
            auth.lock()
            st.session_state["_lock_reason"] = "Locked."
            st.rerun()
        if c2.button("🔄 Reload", width="stretch"):
            data.invalidate()
            st.rerun()
        st.markdown("<div class='sb-foot'>🔐 Encrypted at rest · runs only on this PC</div>", unsafe_allow_html=True)
    return page, period


def _years(store) -> list[str]:
    years = set()
    for k in ("connections", "messages", "reactions", "shares", "search_queries"):
        for c in store.get(k).select_dtypes("datetime").columns:
            years |= set(store.get(k)[c].dropna().dt.year.astype(int))
    return [str(y) for y in sorted(years, reverse=True)][:8]


def _status_card(vault, key, store) -> None:
    entries = vault.entries(key)
    rep = store.report
    chips = "".join(
        f"<span class='sb-chip{' on' if any(store.has(k) for k in ks) else ''}'>{'✓ ' if any(store.has(k) for k in ks) else ''}{g}</span>"
        for g, ks in GROUPS.items())
    health = ""
    if rep is not None and rep.files:
        bad = rep.counts.get("DEGRADED", 0) + rep.counts.get("UNREADABLE", 0)
        changed = rep.counts.get("CHANGED", 0)
        if bad or changed:
            health = f"<span class='sb-chip warn'>⚠ {bad + changed} file(s) changed</span>"
    upd = max((e.added for e in entries), default="")
    upd = f"updated {pd.Timestamp(upd):%d %b}" if upd else "no data yet"
    st.markdown(f"<div class='sb-card'><div class='sb-card-top'><span><b>{len(entries)}</b> uploads · "
                f"{html.escape(upd)}</span><span><b>{len(store.loaded_keys)}</b> datasets</span></div>"
                f"<div class='sb-chips'>{chips}{health}</div></div>", unsafe_allow_html=True)
    if not entries:
        st.info("Start here: **Add / manage data** ↓", icon="👇")


def _data_panel(vault, key, paths) -> None:
    uploads = st.file_uploader("LinkedIn files or the whole archive (.zip)", type=["csv", "xlsx", "zip"],
                               accept_multiple_files=True, key="uploader",
                               help="Files are encrypted immediately. Identical files are skipped.")
    new, dup = data.save_uploads(vault, key, uploads)
    if new or dup:
        st.toast(f"🔐 {new} file(s) encrypted and saved" + (f", {dup} already stored" if dup else ""))
        data.invalidate()
        st.rerun()
    st.caption(f"Or drop files into `data/inbox/`: they're encrypted on the next run and the plain copies deleted.")
    entries = sorted(vault.entries(key), key=lambda e: e.added, reverse=True)
    if entries:
        st.markdown(f"**Stored uploads ({len(entries)})**")
        labels = {f"{e.name} · {pd.Timestamp(e.added):%d %b %Y %H:%M} · {e.size / 1024:,.0f} KB": e.id for e in entries}
        pick = st.selectbox("Stored upload", list(labels), key="lib_pick", label_visibility="collapsed")
        if st.button("🗑️ Remove this upload", key="lib_del"):
            vault.remove(key, labels[pick])
            data.invalidate()
            st.rerun()
