"""Work out which dataset a file belongs to.

1. By file name (``Connections.csv`` -> connections). Browser suffixes such as
   ``(1)`` and LinkedIn's split-file suffix ``_1`` are ignored.
2. If the name is unknown, by content: a dataset whose ``signature`` headers
   are all present wins. This survives LinkedIn renaming a file.
3. Otherwise the file is UNKNOWN: still kept, shown in the Data explorer and
   reported in the inspection report (it may be a new file LinkedIn added).

Zip archives are expanded; Excel files are checked for LinkedIn analytics sheets.
"""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass

from .schema import DATASETS, FILE_INDEX, header_variants, normalize_file_stem, normalize_header

ANALYTICS_SHEETS = ("DISCOVERY", "ENGAGEMENT", "TOP POST", "FOLLOWER", "DEMOGRAPHIC")
MAX_MEMBER_BYTES = 200 * 1024 * 1024      # refuse absurdly large zip members (zip-bomb guard)
MAX_MEMBERS = 500


@dataclass
class Member:
    """One data file (a plain upload or a file inside a zip)."""

    name: str        # display name, e.g. 'Export.zip › Connections.csv'
    file_name: str   # base name, e.g. 'Connections.csv'
    raw: bytes


def classify_by_name(file_name: str) -> str | None:
    """Dataset key for a file name, or None if the name is unknown."""
    return FILE_INDEX.get(normalize_file_stem(file_name))


def classify_by_headers(headers: list[str]) -> str | None:
    """Dataset key whose signature headers are all present, or None."""
    norm = {v for h in headers for v in header_variants(h)}
    for d in DATASETS:
        if d.signature and all(normalize_header(s) in norm for s in d.signature):
            return d.key
    return None


def expand(name: str, raw: bytes) -> tuple[list[Member], list[str]]:
    """Return the data files in an upload (zip archives are opened). Never raises."""
    low = name.lower()
    if not low.endswith(".zip"):
        if low.endswith((".csv", ".xlsx")):
            return [Member(name, name.replace("\\", "/").rsplit("/", 1)[-1], raw)], []
        return [], [f"{name}: unsupported file type"]
    members, problems = [], []
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            infos = [i for i in zf.infolist() if not i.is_dir()]
            for info in infos[:MAX_MEMBERS]:
                base = info.filename.rsplit("/", 1)[-1]
                if not base.lower().endswith((".csv", ".xlsx")):
                    continue
                if info.file_size > MAX_MEMBER_BYTES:
                    problems.append(f"{name} › {base}: skipped (too large)")
                    continue
                members.append(Member(f"{name} › {info.filename}", base, zf.read(info)))
            if len(infos) > MAX_MEMBERS:
                problems.append(f"{name}: only the first {MAX_MEMBERS} files were read")
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        problems.append(f"{name}: not a readable zip ({type(exc).__name__})")
    return members, problems


def is_analytics_workbook(sheet_names: list[str]) -> bool:
    """True if the workbook has LinkedIn analytics sheets (DISCOVERY, ENGAGEMENT, ...)."""
    up = [s.upper() for s in sheet_names]
    return any(k in s for s in up for k in ANALYTICS_SHEETS)
