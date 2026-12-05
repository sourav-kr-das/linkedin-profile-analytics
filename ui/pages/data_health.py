"""🩺 Data health: the file-structure inspection report, drift, saved reports and the error log."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from lpa import inspection
from ..components import download, empty, fmt_num, hero, insight, kpis, section, table
from . import run_sections

BADGE = {"OK": "🟢", "CHANGED": "🟡", "EMPTY": "⚪", "DEGRADED": "🟠", "UNKNOWN": "🔵", "UNREADABLE": "🔴", "NOT FOUND": "⚫"}


def render(ctx) -> None:
    """Draw the 🩺 Data health page."""
    hero("🩺 Data health", "Checks every file's structure so LinkedIn format changes never break the app silently.")
    run_sections(ctx, {"Current report": current, "Changes since last report": drift,
                       "Merging & duplicates": merging, "Saved reports": saved, "Error log": errors}, "dh_sec")


def current(ctx) -> None:
    """Section 'Current report' of the 🩺 Data health page."""
    rep = ctx.store.report
    if rep is None or not rep.files:
        return empty("No files loaded yet.")
    c = rep.counts
    kpis([("Files checked", fmt_num(len(rep.files))), ("🟢 OK", fmt_num(c["OK"])),
          ("🟡 Changed", fmt_num(c["CHANGED"])), ("🟠 Degraded / 🔴 unreadable", fmt_num(c["DEGRADED"] + c["UNREADABLE"])),
          ("⚪ Empty", fmt_num(c["EMPTY"])), ("🔵 Unknown files", fmt_num(c["UNKNOWN"])),
          ("⚫ Known but not found", fmt_num(c["NOT FOUND"]))], per_row=4)
    if rep.healthy:
        insight("All files were read. Statistics are complete for every dataset that was found.")
    else:
        insight("Some files are missing columns the main statistics rely on. Those sections show partial results; "
                "everything else works normally.", warn=True)
    status = st.selectbox("Show", ["All", "Needs attention"] + inspection.STATUS_ORDER, key="dh_filter")
    rows = []
    for f in rep.files:
        problems = [i["detail"] for i in f.issues if i["level"] != "info"]
        rows.append({"status": f"{BADGE.get(f.status, '')} {f.status}", "file": f.file, "dataset": f.title,
                     "rows": f.rows, "missing required": ", ".join(f.missing_required),
                     "missing optional": ", ".join(f.missing_optional), "new columns": ", ".join(f.new_columns),
                     "problems": "; ".join(problems), "_s": f.status})
    t = pd.DataFrame(rows)
    if status == "Needs attention":
        t = t[t["_s"].isin(["DEGRADED", "UNREADABLE", "CHANGED", "UNKNOWN"])]
    elif status != "All":
        t = t[t["_s"] == status]
    t = t.assign(_o=t["_s"].map(inspection.STATUS_ORDER.index)).sort_values(["_o", "file"])
    table(t.drop(columns=["_s", "_o"]))
    with st.expander("What the statuses mean"):
        for s, h in inspection.STATUS_HELP.items():
            st.markdown(f"{BADGE.get(s, '')} **{s}** — {h}")
    if rep.not_found:
        section("Known datasets not found")
        table(pd.DataFrame(rep.not_found)[["title", "used_by"]])
    st.download_button("⬇️ Download report (Markdown)", rep.to_markdown(), "inspection_report.md", "text/markdown")
    st.download_button("⬇️ Download report (JSON)", json.dumps(rep.to_dict(), indent=2, default=str),
                       "inspection_report.json", "application/json")
    st.caption(f"Reports are also saved automatically in `{ctx.paths.reports}` whenever the structure changes. "
               "They contain only file structure (names, counts) — never your data.")


def drift(ctx) -> None:
    """Section 'Changes since last report' of the 🩺 Data health page."""
    rep = ctx.store.report
    if rep is None:
        return empty("No report yet.")
    if not rep.drift:
        return st.success("No structural changes compared with the previous report.")
    t = pd.DataFrame(rep.drift)
    t["level"] = t["level"].map({"warning": "⚠️ warning", "info": "ℹ️ info"})
    table(t[["level", "dataset", "change"]])


def merging(ctx) -> None:
    """Section 'Merging & duplicates' of the 🩺 Data health page."""
    log = pd.DataFrame(ctx.store.merge_log)
    if log.empty:
        return empty("Nothing merged yet.")
    log["duplicates removed"] = log["rows_in"] - log["rows_out"]
    kpis([("Datasets", fmt_num(len(log))), ("Rows read", fmt_num(log["rows_in"].sum())),
          ("Rows kept", fmt_num(log["rows_out"].sum())), ("Duplicates removed", fmt_num(log["duplicates removed"].sum()))])
    table(log.rename(columns={"rows_in": "rows read", "rows_out": "rows kept"}))
    if ctx.store.load_problems:
        section("Load problems")
        for p in ctx.store.load_problems:
            st.markdown(f"- {p}")


def saved(ctx) -> None:
    """Section 'Saved reports' of the 🩺 Data health page."""
    files = inspection.history(ctx.paths.reports)
    if not files:
        return empty("No saved reports yet.")
    pick = st.selectbox("Saved report", [f.name for f in files], key="dh_saved")
    path = ctx.paths.reports / pick
    data = json.loads(path.read_text(encoding="utf-8"))
    kpis([(k, fmt_num(v)) for k, v in data.get("counts", {}).items() if v], per_row=4)
    md = path.with_suffix(".md")
    if md.exists():
        with st.expander("Report"):
            st.markdown(md.read_text(encoding="utf-8"))


def errors(ctx) -> None:
    """Section 'Error log' of the 🩺 Data health page."""
    p = ctx.paths.error_log
    if not p.exists() or not p.read_text(encoding="utf-8").strip():
        return st.success("No errors logged.")
    lines = p.read_text(encoding="utf-8").strip().splitlines()[-200:]
    t = pd.DataFrame([l.split(" | ", 3) for l in lines], columns=["time", "section", "error", "where"])
    table(t.iloc[::-1])
    st.caption("Only the section name, error type and code location are logged — never your data.")
    if st.button("Clear error log"):
        p.write_text("", encoding="utf-8")
        st.rerun()
