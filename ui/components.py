"""Re-usable UI building blocks so every page looks and behaves the same."""
from __future__ import annotations

import html
import logging
import traceback
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from lpa.security import mask_value

log = logging.getLogger("lpa")
ERROR_LOG: Path | None = None        # set by app.py -> data/reports/app_errors.log


# --------------------------------------------------------------------------- error isolation
@contextmanager
def safe_section(name: str):
    """Run a block of UI code; if it fails, show a friendly note instead of crashing the app.

    The technical details go to ``data/reports/app_errors.log`` (exception type and code
    location only - never data values), so problems can be diagnosed later.
    """
    # st.stop() / st.rerun() raise BaseException subclasses, so they pass through untouched.
    try:
        yield
    except Exception as exc:  # noqa: BLE001
        _log_error(name, exc)
        st.warning(f"**{name}** couldn't be shown with the current data. The rest of the app works normally. "
                   "Details were saved to the error log (🩺 Data health).", icon="⚠️")


def _log_error(name: str, exc: Exception) -> None:
    frames = traceback.extract_tb(exc.__traceback__)
    where = " <- ".join(f"{Path(f.filename).name}:{f.lineno}" for f in frames[-3:])
    line = f"{datetime.now().isoformat(timespec='seconds')} | {name} | {type(exc).__name__} | {where}\n"
    log.warning(line.strip())
    if ERROR_LOG is not None:
        try:
            ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
            with open(ERROR_LOG, "a", encoding="utf-8") as fh:
                fh.write(line)
        except OSError:
            pass


# --------------------------------------------------------------------------- text blocks
def hero(title: str, subtitle: str = "") -> None:
    """Blue page header with a title and subtitle."""
    st.markdown(f"<div class='lpa-hero'><h1>{html.escape(title)}</h1>"
                f"<p>{html.escape(subtitle)}</p></div>", unsafe_allow_html=True)


def section(title: str, help_text: str = "") -> None:
    """Small section heading with optional help text."""
    st.markdown(f"<div class='lpa-section'>{html.escape(title)}</div>", unsafe_allow_html=True)
    if help_text:
        st.caption(help_text)


def insight(text: str, warn: bool = False) -> None:
    """Insight card. ``text`` may use **bold** markdown; everything else is escaped."""
    import re
    safe = html.escape(text)
    safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
    st.markdown(f"<div class='lpa-insight{' warn' if warn else ''}'>{safe}</div>", unsafe_allow_html=True)


def empty(message: str) -> None:
    """Friendly 'nothing to show' note."""
    st.info(message, icon="ℹ️")


def picker(label: str, options: list, key: str, index: int = 0, help_text: str | None = None):
    """Dropdown used for every choice in the app (consistent look)."""
    options = list(options)
    if not options:
        return None
    return st.selectbox(label, options, index=min(index, len(options) - 1), key=key, help=help_text)


# --------------------------------------------------------------------------- numbers
def fmt_num(v, digits: int = 0, suffix: str = "") -> str:
    """Format a number with thousands separators; '—' when missing."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "—"
    try:
        return f"{float(v):,.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return str(v)


def kpis(items: list[tuple], per_row: int = 4) -> None:
    """Row(s) of KPI cards. items: (label, value[, delta[, help]])."""
    items = [i for i in items if i is not None]
    for start in range(0, len(items), per_row):
        cols = st.columns(per_row)
        for col, item in zip(cols, items[start:start + per_row]):
            label, value = item[0], item[1]
            delta = item[2] if len(item) > 2 else None
            help_text = item[3] if len(item) > 3 else None
            col.metric(label, value, delta, help=help_text, delta_color="off" if delta and "vs" not in str(delta) else "normal")


# --------------------------------------------------------------------------- charts
def chart(fig, height: int = 340, legend: bool = True) -> None:
    """Show a Plotly figure with the app's standard size, margins and legend placement."""
    has_title = bool(fig.layout.title and fig.layout.title.text)
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=46 if has_title else 8, b=10), title_font_size=15,
                      legend=dict(orientation="h", y=-0.18) if legend else None, showlegend=legend,
                      hoverlabel=dict(bgcolor="white"))
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})


def bar(df, x, y, title, horizontal=False, color=None, height=340, **kw):
    """Bar chart (vertical or horizontal) with the standard styling, or an empty note."""
    if df is None or len(df) == 0:
        return empty(f"No data for “{title}”.")
    if horizontal:
        fig = px.bar(df, x=y, y=x, orientation="h", title=title, color=color, **kw)
        fig.update_yaxes(categoryorder="total ascending", title=None)
    else:
        fig = px.bar(df, x=x, y=y, title=title, color=color, **kw)
        fig.update_xaxes(title=None)
    chart(fig, height, legend=color is not None)


def line(df, x, y, title, height=340, **kw):
    """Line chart with the standard styling, or an empty note."""
    if df is None or len(df) == 0:
        return empty(f"No data for “{title}”.")
    fig = px.line(df, x=x, y=y, title=title, markers=len(df) < 40, **kw)
    fig.update_xaxes(title=None)
    chart(fig, height, legend="color" in kw)


def donut(df, names, values, title, height=320):
    """Donut chart with the standard styling, or an empty note."""
    if df is None or len(df) == 0:
        return empty(f"No data for “{title}”.")
    chart(px.pie(df, names=names, values=values, hole=0.55, title=title), height)


def heatmap(matrix: pd.DataFrame, title: str, height=300):
    """Day × hour heatmap, or an empty note when there is no activity."""
    if matrix is None or matrix.empty or matrix.values.sum() == 0:
        return empty(f"No data for “{title}”.")
    fig = px.imshow(matrix, aspect="auto", color_continuous_scale="Blues", title=title,
                    labels=dict(x="Hour of day", y="", color="Events"))
    chart(fig, height, legend=False)


# --------------------------------------------------------------------------- tables
def table(df: pd.DataFrame, sensitive: list[str] | tuple = (), reveal: bool = False, height: int | None = None,
          column_config: dict | None = None) -> None:
    """Data table with sensitive columns masked unless ``reveal``."""
    if df is None or df.empty:
        return empty("Nothing to show.")
    show = df.copy()
    if not reveal:
        for c in sensitive:
            if c in show.columns:
                show[c] = show[c].map(lambda v, c=c: mask_value(c, v) if pd.notna(v) and str(v) != "" else v)
    kw = {"width": "stretch", "hide_index": True, "column_config": column_config or {}}
    if height:
        kw["height"] = height
    try:
        st.dataframe(show, **kw)
    except ImportError as exc:
        # A broken pyarrow / NumPy install can't render interactive tables. Fall back to plain HTML
        # (escaped) so the data is still visible, and log the cause once.
        _log_error("Interactive table (fallback used)", exc)
        rows = show.head(500)
        st.markdown(f"<div style='max-height:{height or 420}px; overflow:auto'>"
                    + rows.to_html(index=False, escape=True, na_rep="", border=0, classes="lpa-table")
                    + "</div>", unsafe_allow_html=True)
        st.caption(f"Simple table view ({len(rows):,} of {len(show):,} rows). Reinstall packages "
                   "(`pip install -r requirements.txt`) to restore interactive tables.")


def download(df: pd.DataFrame, name: str, label: str = "⬇️ Download CSV", sensitive: bool = False) -> None:
    """CSV download button (warns when the file contains personal data)."""
    if df is None or df.empty:
        return
    if sensitive:
        st.caption("⚠️ This download contains personal data and is **not encrypted** once saved.")
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=name, mime="text/csv")
