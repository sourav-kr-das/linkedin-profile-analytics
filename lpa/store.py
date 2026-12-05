"""Load everything in the vault into one ``DataStore`` with safe accessors.

Pipeline (each step isolated - one bad file never stops the others):

    vault entries --decrypt--> uploads --expand zips--> data files
      --skip identical content--> detect dataset --read--> conform
      --merge exports per dataset--> DataStore + InspectionReport

``DataStore.get(key)`` ALWAYS returns a DataFrame with every canonical column
of that dataset - an empty one if the file is missing, decommissioned or
unreadable. Page code therefore never needs to check for missing columns.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from . import inspection, schema
from .conform import conform, empty_frame
from .detection import classify_by_headers, classify_by_name, expand, is_analytics_workbook
from .inspection import FileReport, InspectionReport
from .library import export_date, merge_frames
from .readers import read_csv_bytes, read_excel_sheets
from .workbook import parse_workbook


@dataclass
class Source:
    """One upload to load (already decrypted)."""

    name: str
    raw: bytes
    added: datetime


@dataclass
class DataStore:
    """All loaded data, conformed and merged, plus the inspection report."""
    frames: dict[str, pd.DataFrame] = field(default_factory=dict)
    unknown: dict[str, pd.DataFrame] = field(default_factory=dict)   # files the app does not know
    merge_log: list[dict] = field(default_factory=list)
    analytics_meta: dict = field(default_factory=dict)
    report: InspectionReport | None = None
    load_problems: list[str] = field(default_factory=list)

    def get(self, key: str) -> pd.DataFrame:
        """Conformed data for ``key`` (copy). Empty-but-complete frame if absent."""
        if key in self.frames:
            return self.frames[key].copy()
        return empty_frame(schema.get(key))

    def has(self, key: str) -> bool:
        """True if the dataset was loaded and has at least one row."""
        return key in self.frames and not self.frames[key].empty

    @property
    def loaded_keys(self) -> list[str]:
        """Datasets that have at least one row."""
        return [k for k in self.frames if not self.frames[k].empty]


def _content_hash(raw: bytes) -> str:
    # In-memory duplicate check only (never stored); the vault uses keyed HMAC on disk.
    return hashlib.sha256(raw).hexdigest()


def build_store(sources: list[Source], previous_report: dict | None = None) -> DataStore:
    """Decrypted uploads -> DataStore. One bad file never stops the others."""
    store = DataStore()
    collected: dict[str, list[tuple[pd.Timestamp, pd.DataFrame]]] = {}
    reports: list[FileReport] = []
    seen: set[str] = set()

    for src in sources:
        when = export_date(src.name, src.added)
        members, problems = expand(src.name, src.raw)
        store.load_problems += problems
        for m in members:
            # Same file name + identical content = the same file seen again (e.g. in two archives).
            h = schema.normalize_file_stem(m.file_name) + ":" + _content_hash(m.raw)
            if h in seen:
                continue
            seen.add(h)
            try:
                if m.file_name.lower().endswith(".xlsx"):
                    _load_workbook(m, when, collected, reports, store)
                else:
                    _load_csv(m, when, collected, reports, store)
            except Exception as exc:  # noqa: BLE001 - isolate the failure, report it, continue
                reports.append(FileReport(m.name, None, "?", "UNREADABLE", 0, [],
                                          issues=[{"level": "error", "code": "load_failed",
                                                   "detail": type(exc).__name__, "column": ""}]))

    # Merge exports per dataset (oldest -> newest).
    for key, items in collected.items():
        spec = schema.get(key)
        items.sort(key=lambda t: t[0])
        frames = [f for _, f in items]
        merged, how = merge_frames(spec, frames)
        # Guarantee every canonical column exists after the merge.
        for c in spec.column_names:
            if c not in merged.columns:
                merged[c] = empty_frame(spec)[c]
        store.frames[key] = merged
        store.merge_log.append({"dataset": spec.title, "exports": len(frames),
                                "rows_in": int(sum(len(f) for f in frames)), "rows_out": int(len(merged)),
                                "how": how})

    store.report = inspection.build_report(reports, set(collected), previous_report)
    return store


def _add(collected, key, when, frame):
    collected.setdefault(key, []).append((when, frame))


def _file_report(name, key, read_headers, conformed, notes, read_error=None) -> FileReport:
    spec = schema.get(key) if key else None
    issues = [i.__dict__ for i in conformed.issues] if conformed else []
    rows = len(conformed.frame) if conformed else 0
    return FileReport(
        file=name, dataset=key, title=spec.title if spec else "Unknown file",
        status=inspection.file_status(rows, key, read_error, issues), rows=rows, headers=read_headers,
        missing_required=[c for c in (conformed.missing if conformed else []) if spec and c in spec.required_columns],
        missing_optional=[c for c in (conformed.missing if conformed else []) if spec and c not in spec.required_columns],
        new_columns=(conformed.extra if conformed and spec and not spec.dynamic else []),
        date_parse_rates=conformed.date_parse_rates if conformed else {}, issues=issues, notes=notes)


def _load_csv(m, when, collected, reports, store):
    res = read_csv_bytes(m.raw)
    if not res.ok:
        reports.append(FileReport(m.name, None, "?", "UNREADABLE", 0, [], notes=res.notes,
                                  issues=[{"level": "error", "code": "unreadable", "detail": res.error, "column": ""}]))
        return
    key = classify_by_name(m.file_name) or classify_by_headers(res.headers)
    if key is None:
        store.unknown[m.name] = res.frame
        reports.append(_file_report(m.name, None, res.headers, None, res.notes))
        return
    conformed = conform(res.frame, schema.get(key), res.headers)
    _add(collected, key, when, conformed.frame)
    reports.append(_file_report(m.name, key, res.headers, conformed, res.notes))


def _load_workbook(m, when, collected, reports, store):
    sheets, err = read_excel_sheets(m.raw)
    if err:
        reports.append(FileReport(m.name, None, "?", "UNREADABLE", 0, [],
                                  issues=[{"level": "error", "code": "unreadable", "detail": err, "column": ""}]))
        return
    if not is_analytics_workbook(list(sheets)):
        store.unknown[m.name] = next(iter(sheets.values()), pd.DataFrame())
        reports.append(FileReport(m.name, None, "Unknown workbook", "UNKNOWN", 0, list(sheets)))
        return
    tables, meta, problems = parse_workbook(sheets)
    store.analytics_meta.update(meta)
    for key, (frame, headers) in tables.items():
        conformed = conform(frame.reset_index(drop=True), schema.get(key), headers)
        _add(collected, key, when, conformed.frame)
        reports.append(_file_report(f"{m.name} › {schema.get(key).title}", key, headers, conformed, problems))
