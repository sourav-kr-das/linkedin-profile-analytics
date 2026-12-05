"""
LinkedIn Profile Analytics
==========================
Personal LinkedIn statistics from LinkedIn's official data exports.
Everything runs on this computer; uploads are stored encrypted.

    streamlit run app.py

Flow of one run (Streamlit re-runs this file on every interaction):
    settings -> unlock vault -> import inbox -> load & inspect data -> sidebar -> page
"""
from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from lpa.config import load_config
from lpa.security import Vault
from ui import auth, components, data, sidebar, theme
from ui.context import Ctx, Paths, resolve_period
from ui.pages import (account, activity, content_performance, data_explorer, data_health, how_linkedin_sees_you,
                      job_search, learning, messages, my_profile, network, overview, settings)

PAGE_RENDERERS = {
    "🏠 Overview": overview.render, "🪪 My profile": my_profile.render, "👥 Network": network.render,
    "💬 Messages": messages.render, "💼 Job search": job_search.render, "📣 Activity": activity.render,
    "📈 Content performance": content_performance.render, "🎓 Learning": learning.render,
    "🧠 How LinkedIn sees you": how_linkedin_sees_you.render, "🔒 Account & security": account.render,
    "🩺 Data health": data_health.render, "🗂️ Data explorer": data_explorer.render, "🛠️ Settings": settings.render,
}


def main() -> None:
    """Run one Streamlit pass: settings → unlock → import inbox → load data → sidebar → page."""
    st.set_page_config(page_title="LinkedIn Profile Analytics", page_icon="📊", layout="wide")
    theme.apply()
    # LPA_HOME lets you keep data + config outside the project folder (also used by the tests).
    paths = Paths(Path(os.environ.get("LPA_HOME") or Path(__file__).resolve().parent))
    components.ERROR_LOG = paths.error_log

    cfg, cfg_error = load_config(paths.config)
    vault = Vault(paths.vault)
    key = auth.require_unlock(vault, int(cfg.get("session_timeout_minutes") or 0))   # stops here when locked

    new, dup = data.import_inbox(vault, key, paths.inbox)
    if new or dup:
        data.invalidate()
        st.toast(f"🔐 Imported {new} file(s) from data/inbox (plain copies deleted)")

    with st.spinner("Decrypting and checking your data…"):
        store = data.load_store(vault, key, paths.reports)

    page, period = sidebar.render(vault, key, store, paths)
    if cfg_error:
        st.sidebar.warning(cfg_error)
    start, end = resolve_period(period)
    ctx = Ctx(store=store, cfg=cfg, paths=paths, vault=vault, key=key, period_label=period, start=start, end=end,
              reveal=bool(st.session_state.get("reveal", False)))

    with components.safe_section(page):           # last line of defence: a page can never crash the app
        PAGE_RENDERERS.get(page, overview.render)(ctx)


if __name__ == "__main__":
    main()
