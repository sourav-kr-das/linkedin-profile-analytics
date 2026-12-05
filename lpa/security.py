"""Encrypted local vault + masking helpers.

Threat model (see docs/SECURITY.md)
-----------------------------------
Protects your LinkedIn data **at rest**: if someone copies the project folder,
steals the laptop disk or the files end up in a backup / cloud sync / Git push,
they get only ciphertext.

How it works
------------
* You choose a passphrase. It is never stored.
* ``scrypt`` (memory-hard, slows down guessing) turns passphrase + random salt
  into a 256-bit master key. HKDF splits it into two independent keys:
  one for encryption, one for content fingerprints.
* Every uploaded file is encrypted with **AES-256-GCM** (authenticated:
  any tampering is detected) under a random 96-bit nonce. The file id is bound
  in as associated data so encrypted files cannot be swapped around.
* On disk, files have random ids - not their names. Names, dates and
  fingerprints live in an encrypted index.
* Fingerprints are HMAC-SHA256 (keyed), so a fingerprint does not reveal or
  confirm file content to anyone without the key.

What it does NOT protect against: malware on your PC while the app is
unlocked, or someone who learns your passphrase. A forgotten passphrase
cannot be recovered - there is deliberately no back door.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .utils import text

VAULT_VERSION = 1
DEFAULT_SCRYPT_N = 2 ** 15          # ~32 MiB memory per guess; raises the cost of brute force
MIN_PASSPHRASE = 12
_VERIFIER = b"linkedin-profile-analytics:vault-ok"
_NONCE = 12

# Lock-out after repeated wrong passphrases (persisted, so a page refresh does not reset it)
MAX_FREE_ATTEMPTS = 5
BASE_LOCK_SECONDS = 30
MAX_LOCK_SECONDS = 15 * 60


class VaultError(Exception):
    """Vault missing, corrupted or tampered with."""


class WrongPassphrase(VaultError):
    """The passphrase does not open this vault."""


class LockedOut(VaultError):
    """Too many wrong attempts; try again later."""

    def __init__(self, seconds: int):
        super().__init__(f"Too many attempts. Try again in {seconds} s.")
        self.seconds = seconds


@dataclass(frozen=True)
class VaultKey:
    """Derived keys. Lives only in memory (Streamlit session), never on disk."""

    enc: bytes      # AES-256-GCM key
    fp: bytes       # HMAC key for fingerprints


@dataclass
class Entry:
    """One stored upload (metadata kept in the encrypted index)."""

    id: str
    name: str
    added: str      # ISO timestamp
    fp: str         # keyed fingerprint of the content
    size: int


# --------------------------------------------------------------------------- #
#  Small helpers                                                               #
# --------------------------------------------------------------------------- #
def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def _unb64(s: str) -> bytes:
    return base64.b64decode(s.encode("ascii"))


def _atomic_write(path: Path, data: bytes) -> None:
    """Write via a temp file + rename so a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{secrets.token_hex(4)}.tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def secure_delete(path: Path) -> None:
    """Best-effort overwrite with random bytes, then delete.

    Note: SSDs and some file systems may keep old copies; full-disk encryption
    (BitLocker / FileVault) is the real protection for deleted data.
    """
    try:
        size = path.stat().st_size
        with open(path, "r+b") as fh:
            fh.write(secrets.token_bytes(max(size, 1)))
            fh.flush()
            os.fsync(fh.fileno())
    except OSError:
        pass
    try:
        path.unlink()
    except OSError:
        pass


def check_passphrase(passphrase: str) -> list[str]:
    """Return a list of problems (empty list = acceptable)."""
    p = passphrase or ""
    problems = []
    if len(p) < MIN_PASSPHRASE:
        problems.append(f"Use at least {MIN_PASSPHRASE} characters.")
    if p and len(set(p)) < 5:
        problems.append("Use more varied characters.")
    if p.lower() in {"password1234", "123456789012", "qwertyuiopas", "linkedin1234"}:
        problems.append("This passphrase is too common.")
    return problems


def passphrase_strength(passphrase: str) -> int:
    """Rough 0-4 score for the UI meter (length + character variety)."""
    p = passphrase or ""
    score = 0
    score += len(p) >= MIN_PASSPHRASE
    score += len(p) >= 16
    score += bool(re.search(r"[a-z]", p) and re.search(r"[A-Z]", p))
    score += bool(re.search(r"\d", p) and re.search(r"[^A-Za-z0-9]", p))
    return min(score, 4)


# --------------------------------------------------------------------------- #
#  The vault                                                                   #
# --------------------------------------------------------------------------- #
class Vault:
    """Encrypted storage for uploaded LinkedIn files.

    Layout::

        <root>/vault.json      salt + scrypt parameters + passphrase verifier (no secrets)
        <root>/index.enc       encrypted list of Entry records
        <root>/blobs/<id>.bin  nonce + AES-256-GCM ciphertext of each upload
        <root>/auth.json       wrong-attempt counter for the lock-out
    """

    def __init__(self, root: Path):
        self.root = Path(root)
        self.meta_path = self.root / "vault.json"
        self.index_path = self.root / "index.enc"
        self.blob_dir = self.root / "blobs"
        self.auth_path = self.root / "auth.json"

    # ------------------------------------------------------------ key handling
    def exists(self) -> bool:
        """True if a vault has been created in this folder."""
        return self.meta_path.exists()

    @staticmethod
    def _derive(passphrase: str, salt: bytes, n: int, r: int, p: int) -> VaultKey:
        master = Scrypt(salt=salt, length=32, n=n, r=r, p=p).derive(passphrase.encode("utf-8"))
        enc = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"lpa-enc").derive(master)
        fp = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"lpa-fp").derive(master)
        return VaultKey(enc=enc, fp=fp)

    def create(self, passphrase: str, scrypt_n: int = DEFAULT_SCRYPT_N) -> VaultKey:
        """Create a new, empty vault. Refuses to overwrite an existing one."""
        if self.exists():
            raise VaultError("A vault already exists.")
        problems = check_passphrase(passphrase)
        if problems:
            raise VaultError(" ".join(problems))
        salt = secrets.token_bytes(16)
        key = self._derive(passphrase, salt, scrypt_n, 8, 1)
        meta = {
            "version": VAULT_VERSION,
            "kdf": {"name": "scrypt", "n": scrypt_n, "r": 8, "p": 1, "salt": _b64(salt)},
            "cipher": "AES-256-GCM",
            "verifier": _b64(self._seal(key, _VERIFIER, b"verifier")),
            "created": datetime.now().isoformat(timespec="seconds"),
        }
        _atomic_write(self.meta_path, json.dumps(meta, indent=2).encode())
        self._write_index(key, [])
        return key

    def _meta(self) -> dict:
        try:
            return json.loads(self.meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise VaultError("Vault metadata is missing or corrupted.") from exc

    def unlock(self, passphrase: str) -> VaultKey:
        """Derive the key and verify it. Applies the wrong-attempt lock-out."""
        wait = self.lockout_remaining()
        if wait > 0:
            raise LockedOut(wait)
        meta = self._meta()
        kdf = meta["kdf"]
        key = self._derive(passphrase or "", _unb64(kdf["salt"]), kdf["n"], kdf["r"], kdf["p"])
        try:
            ok = self._open(key, _unb64(meta["verifier"]), b"verifier") == _VERIFIER
        except VaultError:
            ok = False
        if not ok:
            self._record_failure()
            raise WrongPassphrase("Wrong passphrase.")
        self._reset_failures()
        return key

    # ------------------------------------------------------------ lock-out
    def _auth_state(self) -> dict:
        try:
            return json.loads(self.auth_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"failures": 0, "locked_until": 0}

    def _record_failure(self) -> None:
        st = self._auth_state()
        st["failures"] = int(st.get("failures", 0)) + 1
        extra = st["failures"] - MAX_FREE_ATTEMPTS
        if extra >= 0:
            st["locked_until"] = time.time() + min(BASE_LOCK_SECONDS * 2 ** extra, MAX_LOCK_SECONDS)
        _atomic_write(self.auth_path, json.dumps(st).encode())

    def _reset_failures(self) -> None:
        if self.auth_path.exists():
            _atomic_write(self.auth_path, json.dumps({"failures": 0, "locked_until": 0}).encode())

    def lockout_remaining(self) -> int:
        """Seconds left in the wrong-passphrase lock-out (0 when not locked)."""
        return max(0, int(self._auth_state().get("locked_until", 0) - time.time()))

    # ------------------------------------------------------------ crypto primitives
    @staticmethod
    def _seal(key: VaultKey, data: bytes, aad: bytes) -> bytes:
        nonce = secrets.token_bytes(_NONCE)
        return nonce + AESGCM(key.enc).encrypt(nonce, data, aad)

    @staticmethod
    def _open(key: VaultKey, blob: bytes, aad: bytes) -> bytes:
        try:
            return AESGCM(key.enc).decrypt(blob[:_NONCE], blob[_NONCE:], aad)
        except (InvalidTag, ValueError) as exc:
            raise VaultError("Decryption failed: wrong key or the data was modified.") from exc

    @staticmethod
    def fingerprint(key: VaultKey, raw: bytes, name: str = "") -> str:
        """Keyed fingerprint of (normalized file name + content): HMAC-SHA256, first 16 hex chars.

        The name is normalized ('Export (1).zip' == 'Export.zip'), so a re-downloaded copy is
        recognised as a duplicate, while two *different* files with identical bytes are both kept.
        """
        from .schema import normalize_file_stem
        msg = normalize_file_stem(name).encode() + b"\x00" + raw
        return hmac.new(key.fp, msg, hashlib.sha256).hexdigest()[:16]

    # ------------------------------------------------------------ index
    def _write_index(self, key: VaultKey, entries: list[Entry]) -> None:
        data = json.dumps([asdict(e) for e in entries]).encode()
        _atomic_write(self.index_path, self._seal(key, data, b"index"))

    def entries(self, key: VaultKey) -> list[Entry]:
        """Decrypt and return the index of stored uploads."""
        if not self.index_path.exists():
            return []
        data = self._open(key, self.index_path.read_bytes(), b"index")
        return [Entry(**e) for e in json.loads(data)]

    # ------------------------------------------------------------ files
    def add(self, key: VaultKey, name: str, raw: bytes, added: datetime | None = None) -> tuple[Entry | None, bool]:
        """Encrypt and store ``raw``. Returns (entry, is_new). Identical content is stored once."""
        fp = self.fingerprint(key, raw, name)
        entries = self.entries(key)
        for e in entries:
            if e.fp == fp:
                return e, False
        entry = Entry(id=secrets.token_hex(16), name=Path(str(name)).name, size=len(raw), fp=fp,
                      added=(added or datetime.now()).isoformat(timespec="seconds"))
        _atomic_write(self.blob_dir / f"{entry.id}.bin", self._seal(key, raw, entry.id.encode()))
        self._write_index(key, entries + [entry])
        return entry, True

    def read(self, key: VaultKey, entry_id: str) -> bytes:
        """Decrypt and return one stored upload (VaultError if missing or tampered)."""
        if not re.fullmatch(r"[0-9a-f]{32}", entry_id or ""):
            raise VaultError("Invalid entry id.")
        path = self.blob_dir / f"{entry_id}.bin"
        if not path.exists():
            raise VaultError("Stored file is missing.")
        return self._open(key, path.read_bytes(), entry_id.encode())

    def remove(self, key: VaultKey, entry_id: str) -> None:
        """Remove an upload from the index and securely delete its encrypted file."""
        entries = [e for e in self.entries(key) if e.id != entry_id]
        self._write_index(key, entries)
        secure_delete(self.blob_dir / f"{entry_id}.bin")

    def change_passphrase(self, key: VaultKey, new_passphrase: str, scrypt_n: int | None = None) -> VaultKey:
        """Re-encrypt everything under a new passphrase (old key must be valid)."""
        problems = check_passphrase(new_passphrase)
        if problems:
            raise VaultError(" ".join(problems))
        entries = self.entries(key)
        payloads = {e.id: self.read(key, e.id) for e in entries}
        n = scrypt_n or self._meta()["kdf"]["n"]
        salt = secrets.token_bytes(16)
        new_key = self._derive(new_passphrase, salt, n, 8, 1)
        # Re-fingerprint with the new key; write blobs first, then index, then metadata.
        new_entries = []
        for e in entries:
            raw = payloads[e.id]
            _atomic_write(self.blob_dir / f"{e.id}.bin", self._seal(new_key, raw, e.id.encode()))
            new_entries.append(Entry(e.id, e.name, e.added, self.fingerprint(new_key, raw, e.name), e.size))
        self._write_index(new_key, new_entries)
        meta = self._meta()
        meta["kdf"].update({"n": n, "salt": _b64(salt)})
        meta["verifier"] = _b64(self._seal(new_key, _VERIFIER, b"verifier"))
        _atomic_write(self.meta_path, json.dumps(meta, indent=2).encode())
        return new_key

    def destroy(self) -> None:
        """Erase the whole vault (used by 'Erase all data')."""
        for p in sorted(self.root.rglob("*"), reverse=True):
            if p.is_file():
                secure_delete(p)
            elif p.is_dir():
                try:
                    p.rmdir()
                except OSError:
                    pass


# --------------------------------------------------------------------------- #
#  Masking helpers (used wherever personal data is displayed)                  #
# --------------------------------------------------------------------------- #
def mask_email(value) -> str:
    """'ann.smith@example.com' -> 'a•••@example.com'."""
    v = text(value)
    if "@" not in v:
        return "•••" if v else ""
    user, dom = v.split("@", 1)
    return f"{user[:1]}•••@{dom}"


def mask_phone(value) -> str:
    """'+91 98765 43210' -> '••••••3210'."""
    digits = re.sub(r"\D", "", text(value))
    return "••••••" + digits[-4:] if len(digits) >= 4 else ("•••" if digits else "")


def mask_ip(value) -> str:
    """'49.37.12.200' -> '49.37.•.•' (IPv6: first two groups kept)."""
    v = text(value)
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", v):
        a, b, *_ = v.split(".")
        return f"{a}.{b}.•.•"
    if ":" in v:
        return ":".join(v.split(":")[:2]) + ":•••"
    return "•••" if v else ""


def mask_text(value, keep: int = 0) -> str:
    """Hide a text completely (or keep the first ``keep`` characters)."""
    v = text(value)
    if not v:
        return ""
    return (v[:keep] + "•••") if keep else "••••••"


def mask_value(column: str, value) -> str:
    """Pick the right mask from the column name."""
    c = column.lower()
    if "email" in c:
        return mask_email(value)
    if "phone" in c or c == "number":
        return mask_phone(value)
    if c.endswith("ip") or "ip_address" in c or c == "registration_ip":
        return mask_ip(value)
    return mask_text(value)
