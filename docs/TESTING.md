# Testing

```bash
pip install -r requirements-dev.txt
pytest
```
Tests use **synthetic data only** (`scripts/generate_sample_data.py`), never real exports.

| File | Covers |
|---|---|
| `test_schema.py` | Registry consistency, header / file-name normalization |
| `test_readers.py` | Preambles, encodings, quoted newlines, bad rows, empty / binary files |
| `test_dates.py` | All 15+ LinkedIn date formats, junk → NaT, time-zone conversion |
| `test_conform.py` | Aliases, camelCase, renamed / missing / new columns, types, **25 random column-loss runs** |
| `test_detection.py` | Detection by name and content, zip handling, zip limits |
| `test_inspection.py` | Every status, drift, save-on-change, rotation, **no data values in reports** |
| `test_security.py` | Encryption round-trip, no plaintext on disk, wrong passphrase, lock-out, tampering, blob swapping, duplicates, passphrase change, masking |
| `test_library_store_config.py` | Merging rules, date-format-proof de-duplication, connection gap filling, store guarantees, config |
| `test_analytics.py` | Every statistics function on sample data **and on empty input** |
| `test_resilience.py` | Chaos: dropped / renamed columns, one column left, no rows, broken dates, deleted files — 24 runs |
| `test_app.py` | Real UI: passphrase gate, auto-lock, every page and section (sample, columns removed, empty vault), period filter, masking |
| `test_repo_hygiene.py` | `.gitignore` covers data, server bound to localhost, no data files in the repo |
