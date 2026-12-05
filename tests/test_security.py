"""Vault encryption, tamper detection, lock-out, passphrase change and masking."""
import json

import pytest

from conftest import FAST_SCRYPT, PASS
from lpa import security
from lpa.security import LockedOut, Vault, VaultError, WrongPassphrase


def test_roundtrip_and_no_plaintext_on_disk(vault):
    v, key = vault
    secret = b"First Name,Email\nAnn,ann@example.com\n"
    e, new = v.add(key, "Connections.csv", secret)
    assert new and v.read(key, e.id) == secret
    blob = b"".join(p.read_bytes() for p in v.root.rglob("*") if p.is_file())
    assert b"ann@example.com" not in blob and b"Connections" not in blob     # content AND names encrypted
    assert all(len(p.stem) == 32 for p in v.blob_dir.iterdir())             # random ids, not names


def test_meta_has_no_secrets(vault):
    v, _ = vault
    meta = json.loads(v.meta_path.read_text())
    assert set(meta) == {"version", "kdf", "cipher", "verifier", "created"} and PASS not in v.meta_path.read_text()


def test_unlock_and_wrong_passphrase(vault):
    v, key = vault
    assert v.unlock(PASS) == key
    with pytest.raises(WrongPassphrase):
        v.unlock("not the right passphrase")


def test_lockout_after_repeated_failures(vault, monkeypatch):
    v, _ = vault
    for _ in range(security.MAX_FREE_ATTEMPTS):
        with pytest.raises(WrongPassphrase):
            v.unlock("wrong wrong wrong")
    with pytest.raises(LockedOut):
        v.unlock(PASS)                                   # even the right one waits during lock-out
    monkeypatch.setattr(security.time, "time", lambda: 10 ** 12)
    assert v.unlock(PASS)                                # after the wait it works and resets
    assert v._auth_state()["failures"] == 0


def test_tampered_blob_and_index_detected(vault):
    v, key = vault
    e, _ = v.add(key, "Skills.csv", b"Name\nSQL\n")
    p = v.blob_dir / f"{e.id}.bin"
    data = bytearray(p.read_bytes()); data[-1] ^= 1; p.write_bytes(bytes(data))
    with pytest.raises(VaultError):
        v.read(key, e.id)
    idx = bytearray(v.index_path.read_bytes()); idx[-1] ^= 1; v.index_path.write_bytes(bytes(idx))
    with pytest.raises(VaultError):
        v.entries(key)


def test_swapped_blobs_detected(vault):
    v, key = vault
    a, _ = v.add(key, "A.csv", b"a\n1\n")
    b, _ = v.add(key, "B.csv", b"b\n2\n")
    pa, pb = v.blob_dir / f"{a.id}.bin", v.blob_dir / f"{b.id}.bin"
    ra, rb = pa.read_bytes(), pb.read_bytes()
    pa.write_bytes(rb); pb.write_bytes(ra)
    with pytest.raises(VaultError):
        v.read(key, a.id)


def test_duplicates(vault):
    v, key = vault
    assert v.add(key, "Export.zip", b"same")[1]
    assert not v.add(key, "Export (1).zip", b"same")[1]          # re-downloaded copy
    assert v.add(key, "Other.csv", b"same")[1]                   # different file, identical bytes: kept
    assert len(v.entries(key)) == 2


def test_remove_and_destroy(vault):
    v, key = vault
    e, _ = v.add(key, "A.csv", b"x")
    v.remove(key, e.id)
    assert v.entries(key) == [] and not (v.blob_dir / f"{e.id}.bin").exists()
    v.destroy()
    assert not v.exists()


def test_change_passphrase(vault):
    v, key = vault
    e, _ = v.add(key, "A.csv", b"payload")
    new_key = v.change_passphrase(key, "a brand new passphrase", scrypt_n=FAST_SCRYPT)
    assert v.read(new_key, e.id) == b"payload"
    with pytest.raises(WrongPassphrase):
        v.unlock(PASS)
    assert v.unlock("a brand new passphrase")


def test_create_rules(tmp_path):
    v = Vault(tmp_path / "v")
    with pytest.raises(VaultError):
        v.create("short", scrypt_n=FAST_SCRYPT)
    v.create(PASS, scrypt_n=FAST_SCRYPT)
    with pytest.raises(VaultError):
        v.create(PASS, scrypt_n=FAST_SCRYPT)                     # never overwrite an existing vault


def test_invalid_entry_id_rejected(vault):
    v, key = vault
    with pytest.raises(VaultError):
        v.read(key, "../../etc/passwd")


def test_passphrase_checks():
    assert security.check_passphrase("short")
    assert security.check_passphrase("aaaaaaaaaaaaaaa")
    assert not security.check_passphrase(PASS)
    assert security.passphrase_strength("Abcdefgh1234!@#$xyz") == 4


@pytest.mark.parametrize("fn,value,expected", [
    (security.mask_email, "ann.smith@example.com", "a•••@example.com"),
    (security.mask_phone, "+91 98765 43210", "••••••3210"),
    (security.mask_ip, "49.37.12.200", "49.37.•.•"),
    (security.mask_ip, "2405:201:abcd::1", "2405:201:•••"),
    (security.mask_text, "secret", "••••••"),
])
def test_masks(fn, value, expected):
    assert fn(value) == expected


@pytest.mark.parametrize("fn", [security.mask_email, security.mask_phone, security.mask_ip, security.mask_text])
def test_masks_tolerate_missing(fn):
    import pandas as pd
    for v in (None, pd.NA, float("nan"), ""):
        assert fn(v) == ""
