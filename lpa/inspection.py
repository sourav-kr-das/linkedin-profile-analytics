"""File-structure inspection report.

After every load the app inspects each file against the schema registry and
records, **without any cell values** (only names, counts and rates):

* status per file: OK / CHANGED / DEGRADED / EMPTY / UNKNOWN / UNREADABLE
* missing required / optional columns, new columns, renamed columns
* date parse rates (a drop means LinkedIn changed a date format)
* datasets the app knows but did not find (possibly decommissioned)
* drift compared with the previous saved report

Reports are saved to ``data/reports/`` as JSON (machine-readable) and Markdown
(human-readable) - but only when something changed, so the folder does not
fill up. They are safe to share: they contain no personal data.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from . import __version__
from .schema import DATASETS, REGISTRY

STATUS_ORDER = ["UNREADABLE", "DEGRADED", "UNKNOWN", "CHANGED", "EMPTY", "OK"]
STATUS_HELP = {
    "OK": "Structure matches what the app expects.",
    "CHANGED": "Readable, but LinkedIn changed something (optional column missing, new column, date format).",
    "DEGRADED": "A column the main statistics rely on is missing - those statistics are limited.",
    "EMPTY": "The file has no rows.",
    "UNKNOWN": "A file the app does not know yet (maybe new from LinkedIn). Shown in Data explorer.",
    "UNREADABLE": "The file could not be read at all.",
    "NOT FOUND": "Known dataset with no file - not exported, not requested, or discontinued by LinkedIn.",
}
KEEP_REPORTS = 30


@dataclass
class FileReport:
    """Inspection result for one file: status, rows, headers, missing/new columns, issues."""
    file: str
    dataset: str | None
    title: str
    status: str
    rows: int
    headers: list[str]
    missing_required: list[str] = field(default_factory=list)
    missing_optional: list[str] = field(default_factory=list)
    new_columns: list[str] = field(default_factory=list)
    date_parse_rates: dict = field(default_factory=dict)
    issues: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class InspectionReport:
    """Inspection results for one load, plus datasets not found and drift."""
    created: str
    app_version: str
    files: list[FileReport]
    not_found: list[dict]
    drift: list[dict] = field(default_factory=list)

    # ------------------------------------------------------------------ views
    @property
    def counts(self) -> dict[str, int]:
        """Number of files per status (plus NOT FOUND datasets)."""
        out = {s: 0 for s in STATUS_ORDER}
        for f in self.files:
            out[f.status] = out.get(f.status, 0) + 1
        out["NOT FOUND"] = len(self.not_found)
        return out

    @property
    def healthy(self) -> bool:
        """True when no file is DEGRADED or UNREADABLE."""
        return not any(f.status in ("UNREADABLE", "DEGRADED") for f in self.files)

    def signature(self) -> str:
        """Hash of the structure (not values) - decides whether a new report is saved."""
        parts = sorted((f.file, f.dataset or "", f.status, tuple(f.headers), f.rows) for f in self.files)
        return hashlib.sha256(json.dumps(parts, default=str).encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        """JSON-ready dict of the report including counts and signature."""
        d = asdict(self)
        d["counts"] = self.counts
        d["signature"] = self.signature()
        return d

    def to_markdown(self) -> str:
        """Human-readable Markdown version of the report."""
        c = self.counts
        lines = [f"# Data inspection report", "", f"Created: {self.created} · App {self.app_version}", "",
                 "| Status | Files |", "|---|---|"]
        lines += [f"| {s} | {n} |" for s, n in c.items() if n]
        if self.drift:
            lines += ["", "## Changes since the previous report", ""]
            lines += [f"- **{d['dataset']}**: {d['change']}" for d in self.drift]
        lines += ["", "## Files", "", "| File | Dataset | Status | Rows | Problems |", "|---|---|---|---|---|"]
        for f in sorted(self.files, key=lambda x: (STATUS_ORDER.index(x.status), x.file)):
            probs = "; ".join(i["detail"] for i in f.issues if i["level"] != "info")[:200]
            lines.append(f"| {f.file} | {f.title} | {f.status} | {f.rows} | {probs} |")
        if self.not_found:
            lines += ["", "## Known datasets not found", ""]
            lines += [f"- {n['title']} (used by: {n['used_by']})" for n in self.not_found]
        lines += ["", "_This report contains only file structure (names, counts), never your data._"]
        return "\n".join(lines) + "\n"


def file_status(rows: int, dataset: str | None, read_error: str | None, issues: list[dict]) -> str:
    """Status for one file from its rows, dataset, read error and issues."""
    if read_error:
        return "UNREADABLE"
    if dataset is None:
        return "UNKNOWN"
    if rows == 0:
        return "EMPTY"
    if any(i["code"] == "missing_required_column" for i in issues):
        return "DEGRADED"
    if any(i["level"] in ("warning",) or i["code"] in ("new_columns", "renamed_column") for i in issues):
        return "CHANGED"
    return "OK"


def build_report(files: list[FileReport], found_datasets: set[str], previous: dict | None) -> InspectionReport:
    """Assemble the report for this load and compare it with the previous one."""
    not_found = [{"dataset": d.key, "title": d.title, "used_by": d.used_by}
                 for d in DATASETS if d.key not in found_datasets]
    rep = InspectionReport(datetime.now().isoformat(timespec="seconds"), __version__, files, not_found)
    rep.drift = compare(previous, rep) if previous else []
    return rep


def compare(previous: dict, current: InspectionReport) -> list[dict]:
    """Structural differences between the previous saved report and now."""
    def by_ds(files):
        """Index report files by dataset key (first file per dataset)."""
        out = {}
        for f in files:
            k = f["dataset"] if isinstance(f, dict) else f.dataset
            if k:
                out.setdefault(k, f if isinstance(f, dict) else asdict(f))
        return out

    prev, cur = by_ds(previous.get("files", [])), by_ds(current.files)
    drift = []
    for k in sorted(set(prev) | set(cur)):
        title = REGISTRY[k].title if k in REGISTRY else k
        if k not in cur:
            drift.append({"dataset": title, "change": "file no longer present (decommissioned or not exported)",
                          "level": "warning"})
            continue
        if k not in prev:
            drift.append({"dataset": title, "change": "new file appeared", "level": "info"})
            continue
        added = [h for h in cur[k]["headers"] if h not in prev[k]["headers"]]
        removed = [h for h in prev[k]["headers"] if h not in cur[k]["headers"]]
        if removed:
            drift.append({"dataset": title, "change": "columns removed: " + ", ".join(removed), "level": "warning"})
        if added:
            drift.append({"dataset": title, "change": "columns added: " + ", ".join(added), "level": "info"})
        if prev[k]["status"] != cur[k]["status"]:
            drift.append({"dataset": title, "change": f"status {prev[k]['status']} → {cur[k]['status']}",
                          "level": "warning" if cur[k]["status"] in ("DEGRADED", "UNREADABLE") else "info"})
    return drift


# --------------------------------------------------------------------------- persistence
def latest(report_dir: Path) -> dict | None:
    """The most recently saved report as a dict (None if there is none)."""
    p = Path(report_dir) / "latest.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save(report: InspectionReport, report_dir: Path, force: bool = False) -> Path | None:
    """Save JSON + Markdown if the structure changed since the last report. Returns the JSON path."""
    report_dir = Path(report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    prev = latest(report_dir)
    if not force and prev and prev.get("signature") == report.signature():
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    data = json.dumps(report.to_dict(), indent=2, default=str)
    path = report_dir / f"inspection_{stamp}.json"
    path.write_text(data, encoding="utf-8")
    (report_dir / f"inspection_{stamp}.md").write_text(report.to_markdown(), encoding="utf-8")
    (report_dir / "latest.json").write_text(data, encoding="utf-8")
    old = sorted(report_dir.glob("inspection_*.json"))[:-KEEP_REPORTS]     # rotate
    for p in old:
        p.unlink(missing_ok=True)
        p.with_suffix(".md").unlink(missing_ok=True)
    return path


def history(report_dir: Path) -> list[Path]:
    """Saved report files, newest first."""
    return sorted(Path(report_dir).glob("inspection_*.json"), reverse=True)
