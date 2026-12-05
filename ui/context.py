"""Per-run context handed to every page: data, settings, period and memoised derived tables."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import streamlit as st

from lpa.analytics import common
from lpa.config import build_role_rules, kw_regex, load_product_companies
from lpa.security import Vault, VaultKey
from lpa.store import DataStore


@dataclass(frozen=True)
class Paths:
    """Every file location the app uses, derived from one base folder."""

    base: Path

    @property
    def data(self) -> Path:
        """data/ folder (git-ignored)."""
        return self.base / "data"

    @property
    def vault(self) -> Path:
        """Encrypted vault folder."""
        return self.data / "vault"

    @property
    def inbox(self) -> Path:
        """Drop folder: plain files here are encrypted, then securely deleted."""
        return self.data / "inbox"

    @property
    def reports(self) -> Path:
        """Inspection reports and the section error log."""
        return self.data / "reports"

    @property
    def error_log(self) -> Path:
        """Log of sections that failed (no data values)."""
        return self.reports / "app_errors.log"

    @property
    def config(self) -> Path:
        """Settings file."""
        return self.base / "config" / "config.json"

    @property
    def products(self) -> Path:
        """Product-based company list."""
        return self.base / "config" / "product_companies.txt"


@dataclass
class Ctx:
    """Everything a page needs: data, settings, period, privacy flag and a per-load memo."""
    store: DataStore
    cfg: dict
    paths: Paths
    vault: Vault
    key: VaultKey
    period_label: str = "All time"
    start: pd.Timestamp | None = None
    end: pd.Timestamp | None = None
    reveal: bool = False
    _memo: dict = field(default_factory=dict)

    # ---------------------------------------------------------------- settings-derived
    @property
    def tz(self) -> str:
        """Configured time zone for hour / weekday statistics."""
        return self.cfg.get("timezone") or "UTC"

    @property
    def rules(self):
        """Role classification rules built from the settings."""
        return self.memo("rules", lambda: build_role_rules(self.cfg))

    @property
    def products(self) -> list[str]:
        """Product-based company list."""
        return self.memo("products", lambda: load_product_companies(self.paths.products))

    @property
    def recruiter_rx(self):
        """Regex that flags recruiter / job conversations."""
        return kw_regex(self.cfg.get("recruiter_message_keywords"))

    # ---------------------------------------------------------------- data helpers
    def get(self, key: str) -> pd.DataFrame:
        """Conformed data for a dataset (always has every canonical column)."""
        return self.store.get(key)

    def has(self, key: str) -> bool:
        """True if the dataset was loaded and has at least one row."""
        return self.store.has(key)

    def period(self, df: pd.DataFrame, col: str) -> pd.DataFrame:
        """Apply the sidebar period filter to ``df`` using date column ``col``."""
        return common.filter_period(df, col, self.start, self.end)

    def memo(self, name: str, fn):
        """Compute once per data load (cached in the session, cleared when data changes)."""
        cache = st.session_state.setdefault("_memo", {})
        if name not in cache:
            cache[name] = fn()
        return cache[name]


PERIODS = ["All time", "Last 30 days", "Last 90 days", "Last 12 months", "This year", "Last year"]


def resolve_period(label: str, today=None) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """Sidebar period label -> (start, end). Years ('2024') are accepted too."""
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    if label == "Last 30 days":
        return today - pd.Timedelta(days=29), today
    if label == "Last 90 days":
        return today - pd.Timedelta(days=89), today
    if label == "Last 12 months":
        return today - pd.DateOffset(years=1) + pd.Timedelta(days=1), today
    if label == "This year":
        return pd.Timestamp(year=today.year, month=1, day=1), today
    if label == "Last year":
        return pd.Timestamp(year=today.year - 1, month=1, day=1), pd.Timestamp(year=today.year - 1, month=12, day=31)
    if str(label).isdigit():
        y = int(label)
        return pd.Timestamp(year=y, month=1, day=1), pd.Timestamp(year=y, month=12, day=31)
    return None, None
