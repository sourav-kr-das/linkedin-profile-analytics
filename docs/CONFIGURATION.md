# Configuration

All rules live in `config/config.json` and are editable in **🛠️ Settings**. Missing keys fall back
to safe defaults, so a partial or old config never breaks the app.

| Key | Purpose |
|---|---|
| `timezone` | Time zone for hour / weekday charts (LinkedIn exports are UTC) |
| `home_countries` | Sign-in challenges from other countries are flagged |
| `session_timeout_minutes` | Auto-lock after inactivity |
| `target_roles` | Role → skills, for the skill-gap check |
| `hr_keywords`, `role_groups` | Classify connections' job titles (first match wins) |
| `tech_title_keywords` | "Data / tech" audience share |
| `recruiter_message_keywords` | Flag recruiter / job conversations |
| `skill_vocabulary` | Extra skills recognised in your resume |
| `search_stopwords` | Words ignored in search statistics |
| `checklist.*` | Profile checklist thresholds |
| `cert_expiry_warning_days` | Certification expiry warning |

Keywords are whole words, case-insensitive; a trailing `*` matches any ending (`recruit*`).

`config/product_companies.txt` — one company per line (partial match): your definition of
"product-based".
