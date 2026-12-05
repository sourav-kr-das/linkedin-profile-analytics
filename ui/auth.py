"""Passphrase screens + session security (auto-lock after inactivity)."""
from __future__ import annotations

import time

import streamlit as st

from lpa.security import LockedOut, Vault, VaultError, WrongPassphrase, check_passphrase, passphrase_strength

KEY = "_vault_key"
LAST_SEEN = "_last_activity"


def lock() -> None:
    """Forget the key and every decrypted table held in this session."""
    for k in list(st.session_state.keys()):
        if k.startswith("_") or k in ("store", "reveal"):
            del st.session_state[k]


def require_unlock(vault: Vault, timeout_minutes: int):
    """Return the vault key, or draw the create/unlock screen and stop the script."""
    key = st.session_state.get(KEY)
    now = time.time()
    if key is not None:
        last = st.session_state.get(LAST_SEEN, now)
        if timeout_minutes and now - last > timeout_minutes * 60:
            lock()
            st.session_state["_lock_reason"] = "Locked after inactivity."
        else:
            st.session_state[LAST_SEEN] = now
            return key
    _screen(vault)
    st.stop()


def _screen(vault: Vault) -> None:
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        st.markdown("<div style='height:5vh'></div>", unsafe_allow_html=True)
        st.markdown("<div class='sb-brand' style='border:none'><div class='sb-logo'>in</div><div>"
                    "<div class='sb-title'>LinkedIn Profile Analytics</div>"
                    "<div class='sb-sub'>Encrypted · runs only on this computer</div></div></div>",
                    unsafe_allow_html=True)
        reason = st.session_state.pop("_lock_reason", None)
        if reason:
            st.info(reason, icon="🔒")
        if vault.exists():
            _unlock_form(vault)
        else:
            _create_form(vault)


def _unlock_form(vault: Vault) -> None:
    with st.form("unlock", clear_on_submit=True):
        st.markdown("#### 🔒 Unlock your data")
        pw = st.text_input("Passphrase", type="password", autocomplete="current-password")
        ok = st.form_submit_button("Unlock", type="primary", width="stretch")
    if ok:
        try:
            with st.spinner("Checking…"):
                st.session_state[KEY] = vault.unlock(pw)
            st.session_state[LAST_SEEN] = time.time()
            st.rerun()
        except LockedOut as exc:
            st.error(str(exc))
        except WrongPassphrase:
            st.error("Wrong passphrase.")
        except VaultError as exc:
            st.error(f"The vault could not be opened: {exc}")
    st.caption("Forgot it? The data cannot be recovered (no back door). You can erase the vault "
               "by deleting the `data/vault` folder and start again.")


def _create_form(vault: Vault) -> None:
    st.markdown("#### 🛡️ Create your passphrase")
    st.caption("Everything you upload is encrypted with this passphrase (AES-256-GCM). "
               "It is never stored, and it cannot be recovered — keep it in a password manager.")
    with st.form("create"):
        p1 = st.text_input("Passphrase (12+ characters)", type="password", autocomplete="new-password")
        p2 = st.text_input("Repeat passphrase", type="password", autocomplete="new-password")
        ok = st.form_submit_button("Create encrypted vault", type="primary", width="stretch")
    if ok:
        problems = check_passphrase(p1)
        if p1 != p2:
            problems.append("The two passphrases don't match.")
        if problems:
            for p in problems:
                st.error(p)
            return
        with st.spinner("Creating vault…"):
            st.session_state[KEY] = vault.create(p1)
        st.session_state[LAST_SEEN] = time.time()
        st.rerun()
    st.caption("Strength guide: 16+ characters mixing words, numbers and symbols is strong. "
               f"Example score scale 0–4 (this app requires at least 12 characters).")


def strength_label(p: str) -> str:
    """Human label for the passphrase strength score."""
    return ["Very weak", "Weak", "Fair", "Good", "Strong"][passphrase_strength(p)]
