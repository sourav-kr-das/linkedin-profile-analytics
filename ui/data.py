"""Getting data in and out of the encrypted vault, and building the DataStore."""
from __future__ import annotations

from datetime import datetime

import streamlit as st

from lpa import inspection
from lpa.security import Vault, VaultKey, secure_delete
from lpa.store import DataStore, Source, build_store

ACCEPTED = (".csv", ".xlsx", ".zip")


def import_inbox(vault: Vault, key: VaultKey, inbox) -> tuple[int, int]:
    """Encrypt every file dropped into data/inbox/, then securely delete the plaintext copy."""
    new = dup = 0
    if not inbox.exists():
        return 0, 0
    for p in sorted(inbox.iterdir()):
        if p.is_file() and p.suffix.lower() in ACCEPTED:
            _, is_new = vault.add(key, p.name, p.read_bytes(), datetime.fromtimestamp(p.stat().st_mtime))
            new += is_new
            dup += not is_new
            secure_delete(p)
    return new, dup


def save_uploads(vault: Vault, key: VaultKey, uploads) -> tuple[int, int]:
    """Encrypt files from the uploader into the vault (each upload handled once)."""
    new = dup = 0
    handled = st.session_state.setdefault("_handled_uploads", set())
    for u in uploads or []:
        sig = (u.name, u.size)
        if sig in handled:
            continue
        handled.add(sig)
        _, is_new = vault.add(key, u.name, u.getvalue())
        new += is_new
        dup += not is_new
    return new, dup


def invalidate() -> None:
    """Drop the decrypted data held in the session so it is rebuilt on the next run."""
    for k in ("store", "_store_sig", "_memo"):
        st.session_state.pop(k, None)


def load_store(vault: Vault, key: VaultKey, reports_dir) -> DataStore:
    """Decrypt + build the DataStore once per vault state (kept only in this session's memory)."""
    entries = vault.entries(key)
    sig = tuple(sorted(e.id for e in entries))
    if st.session_state.get("_store_sig") == sig and "store" in st.session_state:
        return st.session_state["store"]
    sources, problems = [], []
    for e in entries:
        try:
            sources.append(Source(e.name, vault.read(key, e.id), datetime.fromisoformat(e.added)))
        except Exception as exc:  # noqa: BLE001 - a corrupted blob must not stop the others
            problems.append(f"{e.name}: {type(exc).__name__}")
    previous = inspection.latest(reports_dir)
    store = build_store(sources, previous)
    store.load_problems += problems
    if store.report is not None and entries:
        inspection.save(store.report, reports_dir)
    st.session_state["store"] = store
    st.session_state["_store_sig"] = sig
    st.session_state["_memo"] = {}
    return store
