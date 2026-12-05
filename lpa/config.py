"""Settings stored in ``config/config.json`` - nothing in the rules is hard-coded.

``load_config`` merges the file on top of ``DEFAULTS`` so a missing or partial
config never breaks the app (unknown keys are kept, missing keys get defaults).
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

DEFAULTS: dict = {
    "timezone": "Asia/Kolkata",            # used for hour / weekday statistics
    "home_countries": ["India"],           # security: sign-in challenges elsewhere are flagged
    "session_timeout_minutes": 15,         # auto-lock after inactivity
    "target_roles": {},
    "hr_keywords": [],
    "role_groups": [],
    "tech_title_keywords": [],
    "recruiter_message_keywords": [],
    "skill_vocabulary": [],
    "search_stopwords": [],
    "checklist": {"headline_min_chars": 40, "summary_min_chars": 300, "min_skills": 5,
                  "good_skills": 15, "role_description_min_chars": 100},
    "cert_expiry_warning_days": 90,
}


def load_config(path: Path) -> tuple[dict, str | None]:
    """Return (config, error message or None). Never raises."""
    cfg = copy.deepcopy(DEFAULTS)
    path = Path(path)
    if not path.exists():
        return cfg, "config.json not found - defaults are used. Open Settings to save one."
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(saved, dict):
            raise ValueError("top level must be an object")
    except (OSError, ValueError) as exc:
        return cfg, f"config.json could not be read ({exc}) - defaults are used."
    for k, v in saved.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict) and k != "target_roles":
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg, None


def save_config(cfg: dict, path: Path) -> None:
    """Write the settings to ``path`` as pretty JSON (creates the folder if needed)."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def kw_regex(words) -> re.Pattern:
    """Keyword list -> case-insensitive whole-word regex. 'recruit*' = any ending."""
    parts = [re.escape(str(w).strip().lower()).replace(r"\*", r"\w*") for w in (words or []) if str(w).strip()]
    if not parts:
        return re.compile(r"(?!x)x")                     # matches nothing
    return re.compile(r"\b(?:" + "|".join(sorted(parts, key=len, reverse=True)) + r")\b", re.I)


def build_role_rules(cfg: dict) -> list[tuple[str, re.Pattern]]:
    """HR first, then the configured role groups (first match wins)."""
    rules = [("HR / Recruiting", kw_regex(cfg.get("hr_keywords")))]
    for g in cfg.get("role_groups") or []:
        if isinstance(g, dict) and g.get("group"):
            rules.append((g["group"], kw_regex(g.get("keywords"))))
    return rules


def classify_role(position, rules) -> str:
    """Role group for a job title using ``rules`` (first match wins)."""
    if not isinstance(position, str) or not position.strip():
        return "Unknown"
    for label, pattern in rules:
        if pattern.search(position):
            return label
    return "Other"


def load_product_companies(path: Path) -> list[str]:
    """Company names from the product-companies file (comments and blanks skipped)."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]


def is_product_company(company, product_list) -> bool:
    """True if ``company`` contains any name from ``product_list`` (case-insensitive)."""
    if not isinstance(company, str) or not company.strip():
        return False
    c = company.lower()
    return any(p.lower() in c for p in product_list)
