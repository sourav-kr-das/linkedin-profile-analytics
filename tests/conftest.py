"""Shared fixtures. All tests use synthetic data from scripts/generate_sample_data.py - never real data."""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import generate_sample_data as gen  # noqa: E402
from lpa.security import Vault  # noqa: E402
from lpa.store import Source, build_store  # noqa: E402

FAST_SCRYPT = 2 ** 10            # tests only: keeps key derivation fast
PASS = "correct horse battery staple"


@pytest.fixture(scope="session")
def sample_files() -> dict[str, bytes]:
    return gen.build_files()


@pytest.fixture(scope="session")
def sample_archive() -> bytes:
    return gen.build_archive()


@pytest.fixture(scope="session")
def sample_workbook() -> bytes:
    return gen.build_analytics_workbook()


@pytest.fixture(scope="session")
def store(sample_archive, sample_workbook):
    return build_store([Source("Complete_LinkedInDataExport_12-04-2026.zip", sample_archive, datetime(2026, 12, 4)),
                        Source("Content_Analytics_SAMPLE.xlsx", sample_workbook, datetime(2026, 12, 4))])


@pytest.fixture
def vault(tmp_path):
    v = Vault(tmp_path / "vault")
    key = v.create(PASS, scrypt_n=FAST_SCRYPT)
    return v, key
