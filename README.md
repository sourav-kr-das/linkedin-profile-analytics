# 📊 LinkedIn Profile Analytics

A private, production-grade analytics app for **your own LinkedIn data**. Upload LinkedIn's official
data export and get statistics on your profile, network, messages, job search, activity, learning,
how LinkedIn's ad system sees you, and your account security — all **encrypted on your computer**.

No scraping. No API keys. Nothing leaves your PC.

```mermaid
flowchart LR
    A[LinkedIn export<br/>.zip · .csv · .xlsx] -->|encrypted on upload| B[(Encrypted vault)]
    B --> C[Detect · read · conform<br/>to schema]
    C --> D[Merge exports<br/>no duplicates]
    C --> R[Inspection report<br/>data/reports]
    D --> E[13 dashboard pages]
```

## Highlights
- **Uses all 50 LinkedIn export files** across 13 pages, plus the Content-analytics workbook.
- **Never breaks when LinkedIn changes its exports.** Missing or renamed columns, new columns,
  removed files, new date formats and corrupted files are all handled. Each page shows whatever
  data is available.
- **Inspection report** for every load, saved to `data/reports/` (JSON + Markdown) with changes since
  the last run. It contains structure only, never your data.
- **Encrypted at rest:** AES-256-GCM with a passphrase-derived key (scrypt). It also has tamper
  detection, lock-out, auto-lock, a localhost-only server and masked personal details.
- **Everything by dropdown:** sidebar menu, a global **Period** filter, and a **Section** picker on every page.
- **Tested:** 328 tests covering unit, property, chaos and end-to-end UI, all on synthetic data.

## Pages
| Page | What you get |
|---|---|
| 🏠 Overview | Profile card, key numbers, 12-month activity calendar, streaks, top insights |
| 🪪 My profile | Profile checklist, career timeline, **resume vs. profile skill gap**, target-role gap check, certifications & verification |
| 👥 Network | Filterable connections (HR, product companies, roles), growth, invitations, people & companies followed |
| 💬 Messages | Reply rate & speed, **needs-reply** list, recruiter leads, top contacts, day×hour heatmap, search |
| 💼 Job search | Applications, saved jobs vs. applied, job alerts, preferences, screening questions, HR contacts to approach |
| 📣 Activity | Posts (hashtags, timing), engagement you give, **4,000+ searches by theme**, saves, polls, media |
| 📈 Content performance | Impressions, engagement rate, top posts, followers, audience (from the analytics .xlsx) |
| 🎓 Learning | LinkedIn Learning courses watched / completed, topics |
| 🧠 How LinkedIn sees you | Ad-targeting profile vs. your skills, inferences, topic expertise, ads clicked / seen elsewhere |
| 🔒 Account & security | Account age, sign-ins by device, security challenges (foreign countries flagged), payments, privacy check |
| 🩺 Data health | Inspection report, changes since last report, merge / duplicate stats, saved reports, error log |
| 🗂️ Data explorer | Any dataset, searchable, masked by default |
| 🛠️ Settings | Every rule (roles, keywords, thresholds, time zone, product companies), privacy, passphrase |

## Quick start
```bash
git clone https://github.com/sourav-kr-das/linkedin-profile-analytics.git
cd linkedin-profile-analytics
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run app.py
```
Create a passphrase, then use **📂 Add / manage data** to upload your LinkedIn archive `.zip`.
Step-by-step guide: **[START_HERE.md](START_HERE.md)**.

Try it without your own data: `python scripts/generate_sample_data.py` creates realistic fake files.

## Project structure
```
linkedin-profile-analytics/
├── app.py                    # entry point
├── lpa/                      # core logic (no UI), fully unit-tested
│   ├── schema.py             #   registry of all 50 LinkedIn files and their columns
│   ├── readers.py            #   robust CSV / XLSX reading
│   ├── dates.py              #   every LinkedIn date format
│   ├── conform.py            #   raw columns → canonical schema (never fails)
│   ├── detection.py          #   which file is which (name, then content); safe zip handling
│   ├── inspection.py         #   inspection report + drift
│   ├── library.py            #   merging repeated exports without duplicates
│   ├── store.py              #   loading pipeline → DataStore with safe accessors
│   ├── security.py           #   encrypted vault + masking
│   ├── config.py · utils.py · workbook.py
│   └── analytics/            #   statistics: profile, network, messages, jobs, activity, …
├── ui/                       # Streamlit interface
│   ├── theme.py · components.py · sidebar.py · auth.py · data.py · context.py
│   └── pages/                #   one module per page
├── config/                   # config.json + product_companies.txt
├── scripts/generate_sample_data.py
├── tests/                    # 328 tests (synthetic data only)
├── docs/                     # architecture, security, resilience, data sources, configuration, testing
├── data/                     # your encrypted vault + reports (git-ignored)
└── .github/workflows/ci.yml
```

## Documentation
| | |
|---|---|
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Layers, data flow, the resilience contract, extending the app |
| [SECURITY](docs/SECURITY.md) | Encryption design, threat model, limits |
| [RESILIENCE](docs/RESILIENCE.md) | How format changes are handled; the inspection report |
| [DATA_SOURCES](docs/DATA_SOURCES.md) | Downloading your data; every file and where it is used |
| [CONFIGURATION](docs/CONFIGURATION.md) | Every setting |
| [TESTING](docs/TESTING.md) | What each test file covers |
| [TROUBLESHOOTING](docs/TROUBLESHOOTING.md) | Common problems |

## Privacy
- Your exports are encrypted the moment they are uploaded; plaintext never touches the disk.
- The app listens only on `127.0.0.1`.
- `data/`, `sample_data/` and every `.csv`, `.xlsx` and `.zip` file are git-ignored. A test enforces this.
- Reports and logs contain structure and error types only, never your data. A test enforces this too.

## Limitations
- The app relies on LinkedIn's export formats. Changes are detected and reported, but a brand-new
  file needs a schema entry before it gets its own statistics. Until then it's viewable in the Data explorer.
- Recruiter detection, the profile checklist and role groups are keyword heuristics you can tune in Settings.
- Times are assumed to be UTC in the exports and converted to your configured time zone.

## Tech stack
Python · pandas · Streamlit · Plotly · cryptography (AES-GCM, scrypt, HKDF) · pytest · GitHub Actions

## License
[MIT](LICENSE)
