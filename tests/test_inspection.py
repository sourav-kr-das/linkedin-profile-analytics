"""Inspection report: statuses, drift, persistence and privacy."""
import json
from datetime import datetime

from lpa import inspection
from lpa.store import Source, build_store


def _store(files: dict, previous=None):
    return build_store([Source(n, raw, datetime(2026, 12, 4)) for n, raw in files.items()], previous)


def test_statuses():
    st = _store({"Skills.csv": b"Name\nSQL\n", "Connections.csv": b"First Name,Company\nA,B\n",
                 "Notes.csv": b"Note,Created On\n", "New_Thing.csv": b"A,B\n1,2\n",
                 "Votes.csv": bytes(range(256)) * 10, "Positions.csv": b"Company Name,Title,Started On,Extra\nA,B,Nov 2026,x\n"})
    status = {f.file: f.status for f in st.report.files}
    assert status == {"Skills.csv": "OK", "Connections.csv": "DEGRADED", "Notes.csv": "EMPTY",
                      "New_Thing.csv": "UNKNOWN", "Votes.csv": "UNREADABLE", "Positions.csv": "CHANGED"}
    assert not st.report.healthy
    assert "Messages" in [n["title"] for n in st.report.not_found]


def test_drift_detects_removed_added_and_disappeared(tmp_path):
    first = _store({"Skills.csv": b"Name\nSQL\n", "Comments.csv": b"Date,Link,Message\n2026-01-01 10:00:00,l,m\n"})
    inspection.save(first.report, tmp_path)
    second = _store({"Skills.csv": b"Name,Level\nSQL,5\n"}, inspection.latest(tmp_path))
    changes = " | ".join(d["change"] for d in second.report.drift)
    assert "columns added: Level" in changes and "no longer present" in changes


def test_saves_only_when_structure_changes_and_rotates(tmp_path, monkeypatch):
    st = _store({"Skills.csv": b"Name\nSQL\n"})
    assert inspection.save(st.report, tmp_path) is not None
    assert inspection.save(st.report, tmp_path) is None            # unchanged -> not saved again
    assert (tmp_path / "latest.json").exists() and list(tmp_path.glob("*.md"))
    monkeypatch.setattr(inspection, "KEEP_REPORTS", 2)
    import time
    for i in range(4):
        time.sleep(1.01)
        inspection.save(_store({"Skills.csv": f"Name\n{'x' * (i + 1)}\n".encode() * (i + 2)}).report, tmp_path, force=True)
    assert len(inspection.history(tmp_path)) == 2


def test_report_contains_no_cell_values(store, tmp_path):
    path = inspection.save(store.report, tmp_path, force=True)
    text = path.read_text() + path.with_suffix(".md").read_text()
    for secret in ("demo.user@example.com", "+91 9000000000", "198.51.100", "notice period", "INV0001", "Snowflake tip"):
        assert secret not in text, secret
    assert json.loads(path.read_text())["counts"]["OK"] > 0


def test_markdown_has_sections(store):
    md = store.report.to_markdown()
    assert "# Data inspection report" in md and "| File | Dataset | Status |" in md
