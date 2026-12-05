# Format changes & the inspection report

LinkedIn changes its exports without notice. The app is built so that **no change can break it**,
and every change is **recorded** so you can see what happened.

## What happens when LinkedIn…
| …changes | The app | Report status |
|---|---|---|
| renames a column slightly (`Date (UTC)` → `Date`) | matches by alias / camelCase / unique prefix | CHANGED (info: renamed) |
| removes an optional column | adds it back empty; related numbers show "—" | CHANGED |
| removes a column the main statistic needs | dataset still loads; that statistic shows partial results | DEGRADED |
| adds a new column | keeps it (visible in Data explorer) | CHANGED (info: new column) |
| changes a date format | unknown formats become empty, not errors; parse rate tracked | CHANGED (warning below 90 %) |
| stops exporting a file | pages show an "not loaded" note | NOT FOUND (+ drift: "no longer present") |
| adds a brand-new file | kept and viewable in Data explorer | UNKNOWN |
| sends an empty file | treated as no data | EMPTY |
| corrupts a file | skipped; every other file still loads | UNREADABLE |

## Status meanings
- 🟢 **OK** – structure matches.
- 🟡 **CHANGED** – readable, something differs (optional column, new column, date format).
- 🟠 **DEGRADED** – a required column is missing; dependent statistics are limited.
- ⚪ **EMPTY** – no rows.
- 🔵 **UNKNOWN** – a file the app doesn't know (yet).
- 🔴 **UNREADABLE** – could not be read at all.
- ⚫ **NOT FOUND** – a known dataset with no file.

## Where reports are saved
`data/reports/`
- `inspection_YYYYMMDD-HHMMSS.json` – full machine-readable report
- `inspection_YYYYMMDD-HHMMSS.md` – human-readable summary
- `latest.json` – the most recent report (used for drift comparison)
- `app_errors.log` – sections that failed: time, section, error type, code location

A new report is written **only when the structure changes**; the last 30 are kept.
Reports contain file and column names, counts and rates — **never your data** — so they are safe
to share when asking for help.

## Changes since last report (drift)
Each new report is compared with the previous one: columns added / removed per dataset, datasets
that disappeared or appeared, and status changes. See **🩺 Data health → Changes since last report**.
