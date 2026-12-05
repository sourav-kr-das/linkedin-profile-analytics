"""🛠️ Settings: preferences, privacy, rules, product companies, security, data."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from lpa.config import DEFAULTS, kw_regex, load_product_companies, save_config
from lpa.security import VaultError, check_passphrase
from lpa.utils import text
from .. import auth, data
from ..components import hero, picker, section
from . import run_sections


def render(ctx) -> None:
    """Draw the 🛠️ Settings page."""
    hero("🛠️ Settings", "Every rule lives in config/config.json — nothing is hard-coded.")
    run_sections(ctx, {"Preferences": preferences, "Privacy": privacy, "Rules": rules,
                       "Product companies": products, "Security": security, "Data": data_mgmt}, "set_sec")


def _save(ctx, new: dict) -> None:
    save_config(new, ctx.paths.config)
    st.session_state.pop("_memo", None)
    st.toast("Saved to config.json")
    st.rerun()


def _split(text: str) -> list[str]:
    return [x.strip() for x in str(text or "").replace("\n", ",").split(",") if x.strip()]


def preferences(ctx) -> None:
    """Section 'Preferences' of the 🛠️ Settings page."""
    import zoneinfo
    zones = sorted(zoneinfo.available_timezones()) or ["UTC"]
    tz = ctx.cfg.get("timezone", "UTC")
    new = dict(ctx.cfg)
    new["timezone"] = st.selectbox("Time zone (for hour / weekday charts)", zones,
                                   index=zones.index(tz) if tz in zones else 0)
    new["home_countries"] = _split(st.text_input("Home countries (security alerts for other countries)",
                                                 ", ".join(ctx.cfg.get("home_countries", []))))
    new["session_timeout_minutes"] = st.selectbox("Auto-lock after inactivity (minutes)", [5, 10, 15, 30, 60],
                                                  index=[5, 10, 15, 30, 60].index(ctx.cfg.get("session_timeout_minutes", 15))
                                                  if ctx.cfg.get("session_timeout_minutes", 15) in [5, 10, 15, 30, 60] else 2)
    new["cert_expiry_warning_days"] = st.number_input("Warn when a certification expires within (days)", 0, 730,
                                                      int(ctx.cfg.get("cert_expiry_warning_days", 90)))
    st.markdown("**Profile checklist thresholds**")
    c = dict(ctx.cfg.get("checklist", {}))
    a, b = st.columns(2)
    c["headline_min_chars"] = a.number_input("Headline minimum characters", 0, 220, int(c.get("headline_min_chars", 40)))
    c["summary_min_chars"] = b.number_input("About minimum characters", 0, 2600, int(c.get("summary_min_chars", 300)))
    c["min_skills"] = a.number_input("Skills: minimum", 0, 100, int(c.get("min_skills", 5)))
    c["good_skills"] = b.number_input("Skills: good level", 0, 100, int(c.get("good_skills", 15)))
    c["role_description_min_chars"] = a.number_input("Role description minimum characters", 0, 2000,
                                                     int(c.get("role_description_min_chars", 100)))
    new["checklist"] = c
    if st.button("💾 Save preferences", type="primary", disabled=new == ctx.cfg):
        _save(ctx, new)


def privacy(ctx) -> None:
    """Section 'Privacy' of the 🛠️ Settings page."""
    st.toggle("Show personal details (emails, phones, IPs, message text, salary answers)", key="reveal",
              help="Off by default so you can share your screen safely. Resets when the app locks.")
    st.caption("Masked: email addresses, phone numbers, IP addresses, message content, screening answers, "
               "resume text, invoice numbers and other columns marked sensitive in the schema.")


def _editor(df, key):
    """Editable table; falls back to a read-only view if the table component isn't available."""
    try:
        return st.data_editor(df, num_rows="dynamic", width="stretch", hide_index=True, key=key)
    except ImportError:
        st.info("The table editor isn't available on this install - edit config/config.json directly, "
                "or reinstall packages with `pip install -r requirements.txt`.")
        st.markdown(df.to_html(index=False, escape=True), unsafe_allow_html=True)
        return df


def rules(ctx) -> None:
    """Section 'Rules' of the 🛠️ Settings page."""
    new = json.loads(json.dumps(ctx.cfg))
    kind = picker("Edit", ["Target roles", "HR keywords & role groups", "Recruiter message keywords",
                           "Skill vocabulary", "Search stop-words"], "rules_kind")
    st.caption("Keywords are whole words, case-insensitive. End with * for any ending: **recruit*** matches recruiter.")
    if kind == "Target roles":
        df = pd.DataFrame({"Role": list(ctx.cfg.get("target_roles", {})),
                           "Skills (comma-separated)": [", ".join(v) for v in ctx.cfg.get("target_roles", {}).values()]})
        ed = _editor(df, "ed_roles")
        new["target_roles"] = {text(r): _split(text(s)) for r, s in zip(ed["Role"], ed["Skills (comma-separated)"])
                               if text(r)}
    elif kind == "HR keywords & role groups":
        new["hr_keywords"] = _split(st.text_area("HR / recruiter title keywords", ", ".join(ctx.cfg.get("hr_keywords", []))))
        df = pd.DataFrame({"Group": [g.get("group", "") for g in ctx.cfg.get("role_groups", [])],
                           "Keywords": [", ".join(g.get("keywords", [])) for g in ctx.cfg.get("role_groups", [])]})
        ed = _editor(df, "ed_groups")
        new["role_groups"] = [{"group": text(g), "keywords": _split(text(k))} for g, k in zip(ed["Group"], ed["Keywords"])
                              if text(g)]
        test = st.text_input("🧪 Test a job title", placeholder="e.g. Senior Talent Acquisition Partner")
        if test:
            from lpa.config import build_role_rules, classify_role
            st.write("→ " + classify_role(test, build_role_rules(new)))
    elif kind == "Recruiter message keywords":
        new["recruiter_message_keywords"] = _split(st.text_area("Keywords", ", ".join(ctx.cfg.get("recruiter_message_keywords", [])), height=140))
        test = st.text_input("🧪 Test a message")
        if test:
            st.write("→ Recruiter / job lead" if kw_regex(new["recruiter_message_keywords"]).search(test) else "→ Not detected")
    elif kind == "Skill vocabulary":
        new["skill_vocabulary"] = _split(st.text_area("Extra skill names recognised in your resume", ", ".join(ctx.cfg.get("skill_vocabulary", [])), height=140))
    else:
        new["search_stopwords"] = _split(st.text_area("Words ignored in search statistics", ", ".join(ctx.cfg.get("search_stopwords", [])), height=140))
    if st.button("💾 Save rules", type="primary", disabled=new == ctx.cfg):
        _save(ctx, new)


def products(ctx) -> None:
    """Section 'Product companies' of the 🛠️ Settings page."""
    txt = st.text_area("One company per line (partial, case-insensitive match)",
                       "\n".join(load_product_companies(ctx.paths.products)), height=320)
    if st.button("💾 Save product companies", type="primary"):
        ctx.paths.products.parent.mkdir(parents=True, exist_ok=True)
        ctx.paths.products.write_text("\n".join(_split(txt.replace("\n", ","))) + "\n", encoding="utf-8")
        st.session_state.pop("_memo", None)
        st.toast("Saved")
        st.rerun()


def security(ctx) -> None:
    """Section 'Security' of the 🛠️ Settings page."""
    section("Change passphrase", "Re-encrypts every stored file with a new key.")
    with st.form("chpw", clear_on_submit=True):
        old = st.text_input("Current passphrase", type="password")
        p1 = st.text_input("New passphrase (12+ characters)", type="password")
        p2 = st.text_input("Repeat new passphrase", type="password")
        ok = st.form_submit_button("Change passphrase")
    if ok:
        problems = check_passphrase(p1) + (["New passphrases don't match."] if p1 != p2 else [])
        if problems:
            for p in problems:
                st.error(p)
        else:
            try:
                key = ctx.vault.unlock(old)
                with st.spinner("Re-encrypting…"):
                    st.session_state[auth.KEY] = ctx.vault.change_passphrase(key, p1)
                st.success("Passphrase changed.")
            except VaultError as exc:
                st.error(str(exc))
    section("How your data is protected")
    st.markdown("""
- **Encryption at rest:** AES-256-GCM per file; key from your passphrase via scrypt (memory-hard).
- **No plaintext on disk:** uploads are encrypted before saving; stored file names are random.
- **Tamper detection:** a modified file fails authentication and is reported, never silently used.
- **Local only:** the server listens on 127.0.0.1, so other devices on your network can't open it.
- **Auto-lock:** after inactivity the key and decrypted data are wiped from memory.
- **Lock-out:** repeated wrong passphrases trigger an increasing wait.
""")


def data_mgmt(ctx) -> None:
    """Section 'Data' of the 🛠️ Settings page."""
    section("Erase all data", "Securely deletes the encrypted vault. Reports and settings are kept.")
    confirm = st.text_input("Type ERASE to confirm")
    if st.button("🗑️ Erase vault", disabled=confirm != "ERASE"):
        ctx.vault.destroy()
        auth.lock()
        data.invalidate()
        st.rerun()
