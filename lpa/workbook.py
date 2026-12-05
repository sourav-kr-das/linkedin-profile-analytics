"""Parse LinkedIn's *Content analytics* Excel export into plain tables.

The workbook has sheets such as DISCOVERY, ENGAGEMENT, TOP POSTS, FOLLOWERS and
DEMOGRAPHICS, each with a few title rows above the real table. Header rows are
located by keyword (never by fixed position), so layout tweaks do not break it.

Returns ``{dataset_key: (raw_frame, headers)}`` for ``lpa.conform`` plus a small
``meta`` dict (total followers, overall numbers). Never raises.
"""
from __future__ import annotations

import pandas as pd


def _cell(v, word: str) -> bool:
    return isinstance(v, str) and word in v.strip().lower()


def _header_row(df: pd.DataFrame, word: str, exact: bool = False) -> int | None:
    for i, row in df.iterrows():
        for v in row.values:
            if isinstance(v, str) and ((v.strip().lower() == word) if exact else (word in v.strip().lower())):
                return i
    return None


def _table(df: pd.DataFrame, idx: int) -> tuple[pd.DataFrame, list[str]]:
    headers = [str(c).strip() if pd.notna(c) else "" for c in df.iloc[idx]]
    body = df.iloc[idx + 1:].copy()
    body.columns = [h or f"_blank{j}" for j, h in enumerate(headers)]
    body = body[[c for c in body.columns if not c.startswith("_blank")]].dropna(how="all")
    return body.astype("string"), [h for h in headers if h]


def _top_posts(df: pd.DataFrame):
    idx = next((i for i, r in df.iterrows() if any(_cell(v, "url") for v in r.values)), None)
    if idx is None:
        return None
    header = list(df.iloc[idx])
    blocks = []
    for j, h in enumerate(header):
        if _cell(h, "url"):
            block = df.iloc[idx + 1:, j:j + 3].copy()
            block.columns = [str(x).strip() if pd.notna(x) else f"_b{k}" for k, x in enumerate(header[j:j + 3])]
            blocks.append(block.dropna(how="all"))
    merged = blocks[0]
    for b in blocks[1:]:
        url_col = next(c for c in b.columns if "url" in c.lower())
        base_url = next(c for c in merged.columns if "url" in c.lower())
        extra = [c for c in b.columns if c not in merged.columns]
        merged = merged.merge(b[[url_col] + extra].rename(columns={url_col: base_url}), on=base_url, how="outer")
    merged = merged[[c for c in merged.columns if not str(c).startswith("_b")]]
    return merged.astype("string"), [str(c) for c in merged.columns]


def parse_workbook(sheets: dict[str, pd.DataFrame]) -> tuple[dict, dict, list[str]]:
    """Split an analytics workbook into tables for conform(), plus summary numbers."""
    tables, meta, problems = {}, {}, []
    for name, df in sheets.items():
        key = name.upper()
        try:
            if "ENGAGEMENT" in key:
                i = _header_row(df, "date", exact=True)
                if i is not None:
                    tables["analytics_daily"] = _table(df, i)
            elif "FOLLOWER" in key:
                for _, row in df.iterrows():
                    for j, v in enumerate(row.values):
                        if _cell(v, "total followers"):
                            nums = pd.to_numeric(pd.Series(row.values[j + 1:]).astype(str).str.replace(",", ""),
                                                 errors="coerce").dropna()
                            if len(nums):
                                meta["total_followers"] = float(nums.iloc[0])
                i = _header_row(df, "date", exact=True)
                if i is not None:
                    tables["analytics_followers"] = _table(df, i)
            elif "DEMOGRAPHIC" in key:
                i = _header_row(df, "percent")
                if i is not None:
                    body, headers = _table(df, i)
                    first = body.columns[0]
                    body[first] = body[first].ffill()
                    body = body.rename(columns={first: "Category"})
                    tables["analytics_demographics"] = (body, ["Category"] + headers[1:])
            elif "TOP POST" in key:
                tp = _top_posts(df)
                if tp is not None:
                    tables["analytics_posts"] = tp
            elif "DISCOVERY" in key:
                for _, row in df.iterrows():
                    vals = [v for v in row.values if pd.notna(v)]
                    if len(vals) >= 2 and isinstance(vals[0], str):
                        num = pd.to_numeric(str(vals[1]).replace(",", ""), errors="coerce")
                        if pd.notna(num):
                            meta[vals[0].strip().rstrip(":").lower()] = float(num)
        except Exception as exc:  # noqa: BLE001 - one bad sheet must not stop the others
            problems.append(f"sheet '{name}': {type(exc).__name__}")
    return tables, meta, problems
