"""End-to-end UI tests with Streamlit's AppTest: security gate, every page, chaos data, masking."""
import shutil
import time
from datetime import datetime
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from conftest import FAST_SCRYPT, PASS
from lpa.security import Vault

ROOT = Path(__file__).resolve().parents[1]
ENTRY = str(ROOT / "tests" / "app_entry.py")


@pytest.fixture
def home(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    monkeypatch.setenv("LPA_HOME", str(tmp_path))
    return tmp_path


def _vault_with(home: Path, files: dict[str, bytes]):
    v = Vault(home / "data" / "vault")
    key = v.create(PASS, scrypt_n=FAST_SCRYPT)
    for n, raw in files.items():
        v.add(key, n, raw)
    return key


def _app(key=None):
    at = AppTest.from_file(ENTRY, default_timeout=180)
    if key is not None:
        at.session_state["_vault_key"] = key
        at.session_state["_last_activity"] = time.time()
    return at.run()


def _failed_sections(at):
    return [w.value for w in at.warning if "couldn't be shown" in w.value]


# ------------------------------------------------------------------ security gate
def test_first_run_shows_create_passphrase_and_no_data(home):
    at = _app()
    assert not at.exception
    assert any("Create your passphrase" in m.value for m in at.markdown)
    assert len(at.radio) == 0                                 # no menu, no data before unlocking


def test_create_vault_through_the_form(home):
    at = _app()
    at.text_input[0].input("a long enough passphrase")
    at.text_input[1].input("a long enough passphrase")
    at.button[0].click().run()
    assert not at.exception and (home / "data" / "vault" / "vault.json").exists()


def test_mismatched_or_short_passphrase_rejected(home):
    at = _app()
    at.text_input[0].input("short"); at.text_input[1].input("different")
    at.button[0].click().run()
    assert len(at.error) >= 2 and not (home / "data" / "vault" / "vault.json").exists()


def test_wrong_passphrase_shows_error(home):
    _vault_with(home, {})
    at = _app()
    at.text_input[0].input("definitely wrong passphrase")
    at.button[0].click().run()
    assert any("Wrong passphrase" in e.value for e in at.error)


def test_auto_lock_after_inactivity(home):
    key = _vault_with(home, {})
    at = AppTest.from_file(ENTRY, default_timeout=120)
    at.session_state["_vault_key"] = key
    at.session_state["_last_activity"] = time.time() - 24 * 3600
    at.run()
    assert any("Unlock your data" in m.value for m in at.markdown)
    assert "_vault_key" not in at.session_state


# ------------------------------------------------------------------ pages
def _visit_everything(at):
    pages = list(at.radio(key="nav_page").options)
    for page in pages:
        at.radio(key="nav_page").set_value(page).run()
        assert not at.exception, page
        sections = [s for s in at.selectbox if s.label == "Section"]
        for option in (sections[0].options if sections else []):
            [s for s in at.selectbox if s.label == "Section"][0].select(option).run()
            assert not at.exception, f"{page} › {option}"
            assert not _failed_sections(at), f"{page} › {option}: {_failed_sections(at)}"
    return pages


def test_every_page_and_section_with_sample_data(home, sample_archive, sample_workbook):
    key = _vault_with(home, {"Complete_LinkedInDataExport_12-04-2026.zip": sample_archive,
                             "Content_Analytics_SAMPLE.xlsx": sample_workbook})
    at = _app(key)
    assert len(_visit_everything(at)) == 13
    assert list((home / "data" / "reports").glob("inspection_*.json")), "inspection report saved locally"


def test_every_page_with_columns_removed(home, sample_files):
    from test_resilience import mutate
    key = _vault_with(home, mutate(sample_files, 3, "drop_columns"))
    _visit_everything(_app(key))


def test_every_page_with_empty_vault(home):
    _visit_everything(_app(_vault_with(home, {})))


def test_period_filter(home, sample_archive):
    at = _app(_vault_with(home, {"export.zip": sample_archive}))
    for p in at.selectbox(key="period").options:
        at.selectbox(key="period").select(p).run()
        assert not at.exception


def test_personal_details_masked_by_default(home, sample_archive):
    at = _app(_vault_with(home, {"export.zip": sample_archive}))
    at.radio(key="nav_page").set_value("🔒 Account & security").run()
    at.selectbox(key="acc_sec").select("Contact details").run()
    assert not at.exception
    assert not any("demo.user@example.com" in str(getattr(el, "value", "")) for el in at.main)
