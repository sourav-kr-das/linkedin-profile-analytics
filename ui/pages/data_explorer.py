"""🗂️ Data explorer: open any dataset (masked by default), search and download."""
from __future__ import annotations

import streamlit as st

from lpa import schema
from ..components import download, empty, hero, picker, table


def render(ctx) -> None:
    """Draw the 🗂️ Data explorer page."""
    hero("🗂️ Data explorer", "Open any loaded dataset. Personal columns are masked unless you reveal them in Settings.")
    options = {f"{schema.get(k).title}  ({len(ctx.store.frames[k]):,} rows)": ("known", k) for k in sorted(ctx.store.loaded_keys)}
    options.update({f"🔵 {name}  (unknown file)": ("unknown", name) for name in ctx.store.unknown})
    if not options:
        return empty("No data loaded.")
    label = picker("Dataset", list(options), "ex_ds")
    kind, key = options[label]
    if kind == "known":
        spec = schema.get(key)
        df = ctx.get(key)
        sensitive = spec.column_names if spec.sensitive else spec.sensitive_columns
        st.caption(f"Used in: {spec.used_by}")
    else:
        df, sensitive = ctx.store.unknown[key], list(ctx.store.unknown[key].columns)
        st.caption("A file the app doesn't know yet — all columns are treated as personal.")
    q = st.text_input("Filter rows containing", key="ex_q")
    if q:
        df = df[df.astype(str).apply(lambda r: r.str.contains(q, case=False, regex=False)).any(axis=1)]
    st.caption(f"{len(df):,} rows × {df.shape[1]} columns")
    table(df, sensitive=sensitive, reveal=ctx.reveal, height=520)
    download(df if ctx.reveal else df.drop(columns=[c for c in sensitive if c in df.columns]),
             f"{key}.csv", sensitive=ctx.reveal and bool(sensitive))
    if not ctx.reveal and sensitive:
        st.caption("Personal columns are left out of the download while details are hidden.")
