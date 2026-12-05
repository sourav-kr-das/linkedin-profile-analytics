# Security

## What is protected
Your LinkedIn data **at rest** — the files on disk. If the project folder is copied, synced to a
cloud drive, backed up, pushed to Git by mistake or the disk is stolen, only ciphertext is exposed.

| Control | How |
|---|---|
| Encryption | AES-256-GCM (authenticated) per file, random 96-bit nonce |
| Key derivation | scrypt (N=2¹⁵, r=8, p=1, 16-byte random salt) → HKDF-SHA256 splits encryption and fingerprint keys |
| Passphrase | never stored; a verifier blob confirms it; minimum 12 characters |
| File names | stored files have random 128-bit ids; real names live in an encrypted index |
| Tamper detection | any modified byte fails authentication; files are bound to their id (no swapping) |
| Fingerprints | HMAC-SHA256 with a derived key (cannot be used to confirm content without the key) |
| Brute force | memory-hard KDF + persisted lock-out (5 free attempts, then 30 s doubling up to 15 min) |
| Session | key and decrypted data only in the browser session's server memory; **auto-lock** after inactivity; 🔒 Lock button |
| Network | server bound to `127.0.0.1` — other devices on your Wi-Fi cannot reach it; XSRF protection on |
| Error pages | `showErrorDetails = none` — stack traces (which could include data) never reach the browser |
| Logs & reports | contain file names, column names, counts, error types and code locations — **never cell values** (tested) |
| Display | emails, phones, IPs, message text, salary answers, resume text, invoice numbers masked by default |
| Plain copies | files dropped in `data/inbox/` are encrypted then overwritten with random bytes and deleted |
| Git | `.gitignore` excludes `data/`, `sample_data/` and every `.csv/.xlsx/.zip` (tested) |
| Uploads | zip members capped (500 files, 200 MB each) to avoid zip bombs; binary junk rejected |

## What it does not protect against
- Malware or another person using your computer **while the app is unlocked**.
- Someone who learns your passphrase.
- **Downloads you make** from the app (CSV / reports) — they are plain files; the app warns when a
  download contains personal data.
- SSD wear-levelling may keep old copies of overwritten files; use full-disk encryption
  (BitLocker / FileVault) for complete protection.

No software can promise that a breach is impossible; these controls remove the common ways
personal exports leak (copies, syncs, Git, shared screens, network access).

## Forgotten passphrase
There is no recovery — by design. Delete `data/vault/` and upload your exports again.

## Reporting a vulnerability
Please open a private security advisory on GitHub rather than a public issue.
