"""Map a raw LinkedIn table onto its canonical schema - without ever failing.

Guarantees after ``conform``:

1. Every canonical column of the dataset exists (missing ones are all-NA).
2. Date columns are datetime64, number columns are numeric, text is stripped.
3. Extra columns that LinkedIn added are kept (snake_case names) so nothing is lost.
4. Every deviation from the expected structure is recorded as an ``Issue``
   for the inspection report.

Matching order for each canonical column:
    exact normalized name  ->  declared alias  ->  unique prefix match
(prefix match catches renames such as 'Content Last Watched Date (if viewed)'
 becoming 'Content Last Watched Date').
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from .dates import parse_dates, parse_rate
from .schema import DATE, NUMBER, Dataset, header_variants, normalize_header

DATE_PARSE_WARN = 0.9   # warn when fewer than 90 % of a date column's values parse


@dataclass(frozen=True)
class Issue:
    """One observation about a file's structure. Never contains cell values."""

    level: str          # "error" | "warning" | "info"
    code: str           # machine-readable, e.g. "missing_required_column"
    detail: str         # human-readable explanation
    column: str = ""


@dataclass
class ConformResult:
    """Output of ``conform``: the canonical frame plus everything learned about its structure."""
    frame: pd.DataFrame
    mapping: dict[str, str] = field(default_factory=dict)       # canonical -> raw header
    missing: list[str] = field(default_factory=list)            # canonical columns not found
    extra: list[str] = field(default_factory=list)              # raw headers not in the schema
    date_parse_rates: dict[str, float] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)


def snake(text: str) -> str:
    """'Some Header (x)' -> 'some_header_x'."""
    return normalize_header(text).replace(" ", "_") or "column"


def _match(spec: Dataset, headers: list[str]) -> tuple[dict[str, str], list[Issue]]:
    """canonical column -> raw header."""
    norm_to_raw: dict[str, str] = {}
    for h in headers:
        for v in header_variants(h):                             # 'ShareLink' -> 'sharelink' and 'share link'
            norm_to_raw.setdefault(v, h)                         # first wins for duplicates
    mapping, issues, used = {}, [], set()
    for col in spec.columns:
        wanted = [normalize_header(col.name.replace("_", " "))] + [normalize_header(a) for a in col.aliases]
        hit = next((norm_to_raw[w] for w in wanted if w in norm_to_raw and norm_to_raw[w] not in used), None)
        if hit is None:                                          # unique prefix match (renamed header)
            base = wanted[0]
            cands = [raw for norm, raw in norm_to_raw.items() if raw not in used and norm
                     and (norm.startswith(base + " ") or base.startswith(norm + " "))]
            if len(cands) == 1:
                hit = cands[0]
                issues.append(Issue("info", "renamed_column",
                                    f"'{col.name}' matched header '{hit}' by similarity", col.name))
        if hit is not None:
            mapping[col.name] = hit
            used.add(hit)
    return mapping, issues


def _to_number(series: pd.Series) -> pd.Series:
    s = series.astype("string").str.replace(r"[^0-9.\-]", "", regex=True)
    return pd.to_numeric(s, errors="coerce")


def empty_frame(spec: Dataset) -> pd.DataFrame:
    """An empty table with every canonical column and the right types."""
    data = {}
    for c in spec.columns:
        if c.kind == DATE:
            data[c.name] = pd.Series(dtype="datetime64[ns]")
        elif c.kind == NUMBER:
            data[c.name] = pd.Series(dtype="float64")
        else:
            data[c.name] = pd.Series(dtype="string")
    return pd.DataFrame(data)


def conform(raw: pd.DataFrame, spec: Dataset, headers: list[str] | None = None) -> ConformResult:
    """Conform ``raw`` (all-text DataFrame) to ``spec``. Never raises on structure problems."""
    headers = list(headers if headers is not None else raw.columns)
    if raw is None or raw.empty and not headers:
        res = ConformResult(empty_frame(spec), missing=spec.column_names)
        return res

    mapping, issues = _match(spec, headers)
    out = pd.DataFrame(index=raw.index)
    rates: dict[str, float] = {}
    for col in spec.columns:
        if col.name in mapping and mapping[col.name] in raw.columns:
            src = raw[mapping[col.name]]
            if isinstance(src, pd.DataFrame):                   # duplicate header names
                src = src.iloc[:, 0]
            if col.kind == DATE:
                parsed = parse_dates(src)
                rate = parse_rate(src, parsed)
                if rate is not None:
                    rates[col.name] = round(rate, 4)
                    if rate < DATE_PARSE_WARN:
                        issues.append(Issue("warning", "date_format_changed",
                                            f"only {rate:.0%} of '{col.name}' values could be read as dates",
                                            col.name))
                out[col.name] = parsed
            elif col.kind == NUMBER:
                out[col.name] = _to_number(src)
            else:
                out[col.name] = src.astype("string").str.strip()
        else:                                                    # missing -> typed empty column
            out[col.name] = empty_frame(spec)[col.name].reindex(raw.index)

    missing = [c for c in spec.column_names if c not in mapping]
    for c in spec.columns:
        if c.name in missing:
            req = c.required
            issues.append(Issue("error" if req else "warning",
                                "missing_required_column" if req else "missing_column",
                                f"column '{c.name}' not found" + (" - related statistics are limited" if req else ""),
                                c.name))

    # Keep LinkedIn's extra columns (under snake_case names) so nothing is lost.
    used = set(mapping.values())
    extra = [h for h in headers if h not in used and h in raw.columns]
    for h in extra:
        name = snake(h)
        while name in out.columns:
            name += "_x"
        src = raw[h]
        out[name] = (src.iloc[:, 0] if isinstance(src, pd.DataFrame) else src).astype("string")
    if extra and not spec.dynamic:
        issues.append(Issue("info", "new_columns", f"{len(extra)} column(s) not in the schema: "
                            + ", ".join(extra[:10]) + ("…" if len(extra) > 10 else "")))
    if len(raw) == 0:
        # A file with no rows (e.g. 'No conversations found') is EMPTY, not broken:
        # keep the observations but downgrade them to info.
        issues = [Issue("info", i.code, i.detail, i.column) for i in issues]
    return ConformResult(out.reset_index(drop=True), mapping, missing, extra, rates, issues)
