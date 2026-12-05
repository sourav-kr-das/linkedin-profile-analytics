"""Guards against accidental data leaks through Git and insecure server settings."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_gitignore_excludes_personal_data():
    ignore = (ROOT / ".gitignore").read_text()
    for pattern in ("data/*", "sample_data/", "*.csv", "*.xlsx", "*.zip"):
        assert pattern in ignore, pattern


def test_server_is_local_only_and_hides_errors():
    tomllib = pytest.importorskip("tomllib")           # Python 3.11+
    cfg = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text())
    assert cfg["server"]["address"] == "127.0.0.1"
    assert cfg["server"]["enableXsrfProtection"] is True
    assert cfg["client"]["showErrorDetails"] == "none"
    assert cfg["browser"]["gatherUsageStats"] is False


def test_no_data_files_in_repository():
    tracked = [p for p in ROOT.rglob("*") if p.suffix.lower() in (".csv", ".xlsx", ".zip")
               and "sample_data" not in p.parts and ".venv" not in p.parts and "data" not in p.parts]
    assert tracked == []
