"""Robust readers for LinkedIn CSV files.

LinkedIn CSVs are not always clean:

* ``Connections.csv`` starts with a few "Notes:" lines before the real header.
* Some files have a trailing comma, producing an empty ``Unnamed: 7`` column.
* Message text can contain commas, quotes and new lines.
* Encoding is usually UTF-8 (with BOM) but can differ.

``read_csv_bytes`` handles all of that and *never raises*: it returns a
``ReadResult`` that carries the DataFrame plus any problems found, so the
inspection report can show them.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import pandas as pd

ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


@dataclass
class ReadResult:
    """Outcome of reading one file."""

    frame: pd.DataFrame
    headers: list[str] = field(default_factory=list)   # raw headers as found in the file
    notes: list[str] = field(default_factory=list)     # non-fatal observations
    error: str | None = None                           # set when the file could not be read

    @property
    def ok(self) -> bool:
        """True when the file was read without a fatal error."""
        return self.error is None


def _decode(raw: bytes) -> tuple[str, str]:
    """Try the common encodings in order; latin-1 always succeeds as a last resort."""
    for enc in ENCODINGS:
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1"  # pragma: no cover


def _skip_preamble(lines: list[str]) -> int:
    """Index of the first header line, skipping a leading 'Notes:' block."""
    if lines and lines[0].strip().lower().startswith("notes"):
        i = 1
        while i < len(lines) and lines[i].strip():        # the note text
            i += 1
        while i < len(lines) and not lines[i].strip():    # blank lines after it
            i += 1
        return i
    return 0


def looks_binary(raw: bytes) -> bool:
    """True for non-text content (corrupted download, image, zip renamed to .csv ...)."""
    head = raw[:8192]
    if b"\x00" in head:
        return True
    control = sum(1 for b in head if b < 32 and b not in (9, 10, 13))
    return len(head) > 0 and control / len(head) > 0.05


def read_csv_bytes(raw: bytes) -> ReadResult:
    """Read a LinkedIn CSV into an all-text DataFrame. Never raises."""
    notes: list[str] = []
    if not raw or not raw.strip():
        return ReadResult(pd.DataFrame(), notes=["file is empty"])
    if looks_binary(raw):
        return ReadResult(pd.DataFrame(), error="not a text CSV (binary or corrupted content)")
    text, enc = _decode(raw)
    if enc not in ("utf-8-sig", "utf-8"):
        notes.append(f"decoded as {enc}")
    lines = text.splitlines()
    start = _skip_preamble(lines)
    if start:
        notes.append(f"skipped {start} preamble line(s)")
    body = "\n".join(lines[start:])
    if not body.strip():
        return ReadResult(pd.DataFrame(), notes=notes + ["no header found"])

    frame, error = None, None
    for engine in ("c", "python"):                        # the python engine is slower but more forgiving
        try:
            frame = pd.read_csv(io.StringIO(body), dtype=str, keep_default_na=False,
                                on_bad_lines="skip", engine=engine)
            break
        except Exception as exc:                          # noqa: BLE001 - we report, never raise
            error = f"{type(exc).__name__}: {exc}"
    if frame is None:
        return ReadResult(pd.DataFrame(), notes=notes, error=error or "unreadable")

    headers = [str(c).strip() for c in frame.columns]
    frame.columns = headers
    # Drop empty 'Unnamed: n' columns created by trailing commas.
    unnamed = [c for c in headers if c.startswith("Unnamed:") and not frame[c].astype(str).str.strip().any()]
    if unnamed:
        frame = frame.drop(columns=unnamed)
        notes.append(f"dropped {len(unnamed)} empty unnamed column(s)")
        headers = [h for h in headers if h not in unnamed]
    # Blank strings -> NA, drop fully empty rows.
    frame = frame.replace({"": pd.NA}).dropna(how="all").reset_index(drop=True)
    return ReadResult(frame, headers=headers, notes=notes)


def read_excel_sheets(raw: bytes) -> tuple[dict[str, pd.DataFrame], str | None]:
    """Read every sheet of an .xlsx without headers. Returns (sheets, error)."""
    try:
        sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None, header=None)
        return {str(k).strip(): v for k, v in sheets.items()}, None
    except Exception as exc:  # noqa: BLE001
        return {}, f"{type(exc).__name__}: {exc}"
