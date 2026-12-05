# Changelog

## 2.0.0
Complete rebuild for production use.
- **Schema registry** for all 50 LinkedIn export files; every column access goes through it.
- **Never breaks on format changes**: missing columns/files, renamed headers, new columns, changed
  date formats and corrupted files are handled and reported.
- **Inspection report** saved to `data/reports/` (JSON + Markdown) with drift since the previous run.
- **Encrypted vault**: AES-256-GCM + scrypt, encrypted index, tamper detection, lock-out, auto-lock,
  localhost-only server, masked personal data.
- 13 pages, every choice by dropdown, global period filter; new pages for Learning, How LinkedIn sees
  you, Account & security, Data health.
- Resume vs profile skill gap, activity calendar and streaks, search themes, sign-in security review,
  saved-vs-applied jobs, invitations, follows, payments.
- Test suite: unit, property, chaos and end-to-end UI tests (synthetic data only); GitHub Actions CI.
