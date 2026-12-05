"""Profile, career, skills, credentials and resume-vs-profile statistics."""
from __future__ import annotations

import re

import pandas as pd

from ..utils import text


def _txt(v) -> str:
    return text(v)


def profile_card(profile: pd.DataFrame) -> dict:
    """Name, headline, summary... from Profile.csv (empty strings when missing)."""
    if profile.empty:
        return {}
    r = profile.iloc[0]
    g = lambda c: _txt(r.get(c)) if c in profile.columns else ""
    return {"name": f"{g('first_name')} {g('last_name')}".strip(), "headline": g("headline"),
            "summary": g("summary"), "industry": g("industry"), "location": g("geo_location"),
            "websites": g("websites")}


def career(positions: pd.DataFrame, education: pd.DataFrame, today=None) -> pd.DataFrame:
    """One row per job / study period with start, end, current flag and years."""
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    rows = []
    for _, r in positions.iterrows():
        rows.append({"type": "Work", "organisation": _txt(r.get("company_name")), "title": _txt(r.get("title")),
                     "location": _txt(r.get("location")), "description": _txt(r.get("description")),
                     "start": r.get("started_on"), "end": r.get("finished_on")})
    for _, r in education.iterrows():
        rows.append({"type": "Education", "organisation": _txt(r.get("school_name")),
                     "title": _txt(r.get("degree_name")), "location": "", "description": _txt(r.get("notes")),
                     "start": r.get("start_date"), "end": r.get("end_date")})
    if not rows:
        return pd.DataFrame(columns=["type", "organisation", "title", "location", "description", "start", "end",
                                     "current", "end_for_chart", "years"])
    t = pd.DataFrame(rows)
    t["start"], t["end"] = pd.to_datetime(t["start"], errors="coerce"), pd.to_datetime(t["end"], errors="coerce")
    t["current"] = t["end"].isna() & t["start"].notna()
    t["end_for_chart"] = t["end"].fillna(today)
    t["years"] = ((t["end_for_chart"] - t["start"]).dt.days / 365.25).round(1)
    return t.sort_values("start", ascending=False, na_position="last").reset_index(drop=True)


def total_experience_years(career_df: pd.DataFrame) -> float | None:
    """Work experience in years with overlapping jobs counted once."""
    if career_df.empty:
        return None
    w = career_df[(career_df["type"] == "Work") & career_df["start"].notna()].sort_values("start")
    if w.empty:
        return None
    total, cur_s, cur_e = 0, None, None
    for s, e in zip(w["start"], w["end_for_chart"]):
        if cur_s is None:
            cur_s, cur_e = s, e
        elif s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            total += (cur_e - cur_s).days
            cur_s, cur_e = s, e
    total += (cur_e - cur_s).days
    return round(total / 365.25, 1)


# ---------------------------------------------------------------- skills
def skill_list(skills: pd.DataFrame) -> list[str]:
    """Skill names from Skills.csv (blank rows removed)."""
    return [s for s in skills.get("name", pd.Series(dtype="string")).dropna().astype(str).str.strip() if s]


def skill_aliases(skill: str) -> set[str]:
    """'Amazon Web Services (AWS)' -> {'amazon web services (aws)', 'amazon web services', 'aws'}."""
    s = skill.lower().strip()
    out = {s}
    m = re.match(r"^(.*?)\s*\(([^)]+)\)\s*$", s)
    if m:
        out |= {m.group(1).strip(), m.group(2).strip()}
    return {x for x in out if x}


def has_term(text: str, term: str) -> bool:
    """True if ``term`` appears in ``text`` as a whole word (case-insensitive)."""
    return re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", text.lower()) is not None


def skills_in_text(text: str, vocabulary: list[str]) -> list[str]:
    """Vocabulary items (or their aliases) that appear in ``text``."""
    t = _txt(text).lower()
    found = []
    for v in vocabulary:
        if any(has_term(t, a) for a in skill_aliases(v)):
            found.append(v)
    return list(dict.fromkeys(found))


def skills_section(text: str) -> str:
    """The resume's skills section (from a 'SKILLS' heading to the next ALL-CAPS heading).

    Whitespace is kept as-is: text extracted from PDFs separates sections and categories
    with runs of spaces / new lines, which ``resume_terms`` uses as separators.
    Falls back to the whole text when no such heading exists.
    """
    t = str(text or "")
    m = re.search(r"\bSKILLS\b(.*?)(?=\b[A-Z]{3,}(?:[ \t]+[A-Z&]{2,})+\b|$)", t, re.S)
    return m.group(1) if m and m.group(1).strip() else t


def resume_terms(text: str) -> list[str]:
    """Skill-like items from the resume's skills section.

    'Programming: Python, PySpark, SQL   Cloud: AWS S3, Glue' -> ['Python', 'PySpark', 'SQL', 'AWS S3', 'Glue'].
    Separators: commas, pipes, bullets, semicolons, new lines and runs of 2+ spaces.
    Category labels before ':' are dropped.
    """
    out = []
    for piece in re.split(r"[,|•;\n]|\s{2,}", skills_section(text)):
        piece = piece.split(":")[-1] if ":" in piece else piece     # drop 'Category:' labels
        piece = re.sub(r"\s+", " ", piece).strip(" .-&")
        words = piece.split()
        if 1 <= len(words) <= 4 and 2 <= len(piece) <= 40 and re.search(r"[A-Za-z]", piece) and not piece.isdigit():
            out.append(piece)
    return list(dict.fromkeys(out))


def resume_vs_profile(resume_text: str, skills: list[str], vocabulary: list[str]) -> dict:
    """Compare the resume LinkedIn stores with the profile's Skills section.

    * in_both:       skills on the profile that the resume also mentions
    * resume_only:   known skills mentioned in the resume but missing from the profile (quick wins)
    * profile_only:  profile skills the resume never mentions
    """
    if not _txt(resume_text):
        return {"in_both": [], "resume_only": [], "profile_only": skills}
    resume = str(resume_text)
    in_both = [s for s in skills if any(has_term(resume, a) for a in skill_aliases(s))]
    profile_aliases = {a for s in skills for a in skill_aliases(s)}
    candidates = list(dict.fromkeys(list(vocabulary) + resume_terms(resume)))
    resume_only = [v for v in candidates
                   if any(has_term(resume, a) for a in skill_aliases(v))
                   and not (skill_aliases(v) & profile_aliases)
                   and not any(has_term(pa, v.lower()) or has_term(v.lower(), pa) for pa in profile_aliases if len(pa) > 2)]
    profile_only = [s for s in skills if s not in in_both]
    return {"in_both": in_both, "resume_only": resume_only[:40], "profile_only": profile_only}


def endorsement_counts(endorsements: pd.DataFrame) -> pd.DataFrame:
    """Number of endorsements per skill."""
    s = endorsements.get("skill_name", pd.Series(dtype="string")).dropna()
    if s.empty:
        return pd.DataFrame({"skill": pd.Series(dtype="string"), "endorsements": pd.Series(dtype="int64")})
    return s.value_counts().rename_axis("skill").reset_index(name="endorsements")


# ---------------------------------------------------------------- credentials
def certification_status(certs: pd.DataFrame, today=None, warn_days: int = 90) -> pd.DataFrame:
    """Certifications with status Valid / Expiring soon / Expired / No expiry."""
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    t = pd.DataFrame({"certification": certs.get("name"), "issuer": certs.get("authority"),
                      "issued": certs.get("started_on"), "expires": certs.get("finished_on"),
                      "link": certs.get("url")})

    def status(e):
        """Status label for one expiry date."""
        if pd.isna(e):
            return "No expiry"
        if e < today:
            return "Expired"
        if e < today + pd.Timedelta(days=warn_days):
            return "Expiring soon"
        return "Valid"
    t["status"] = t["expires"].apply(status) if len(t) else pd.Series(dtype="string")
    return t


def checklist(card: dict, career_df: pd.DataFrame, skills: list[str], counts: dict, t: dict) -> list[tuple]:
    """(item, done, how-to-fix) - this app's own heuristic, not LinkedIn's profile strength."""
    if not card and career_df.empty and not skills:
        return []
    h, summ = card.get("headline", ""), card.get("summary", "")
    work = career_df[career_df["type"] == "Work"] if not career_df.empty else career_df
    cur = work[work["current"]] if not work.empty else work
    dmin = t.get("role_description_min_chars", 100)
    desc_ok = lambda f: (not f.empty) and f["description"].fillna("").astype(str).str.len().ge(dmin).all()
    items = [
        (f"Headline is descriptive ({t.get('headline_min_chars', 40)}+ characters)",
         len(h) >= t.get("headline_min_chars", 40), "Use role + key technologies, e.g. 'Data Engineer | Snowflake | AWS'."),
        ("Headline mentions your skills", any(has_term(h, a) for s in skills for a in skill_aliases(s)),
         "Recruiters search headlines - add your strongest skills."),
        (f"About section is {t.get('summary_min_chars', 300)}+ characters", len(summ) >= t.get("summary_min_chars", 300),
         "Describe what you do, your impact and your stack."),
        (f"{t.get('min_skills', 5)}+ skills listed", len(skills) >= t.get("min_skills", 5), "Add relevant skills."),
        (f"{t.get('good_skills', 15)}+ skills listed", len(skills) >= t.get("good_skills", 15), "Add skills for your target roles."),
        (f"Current role has a description ({dmin}+ characters)", desc_ok(cur), "Describe outcomes and tools."),
        ("Every role has a description", desc_ok(work), "Add 2–3 lines to each past role."),
        ("Education added", counts.get("education", 0) > 0, "Add your education."),
        ("At least one certification", counts.get("certifications", 0) > 0, "Add certifications (e.g. SnowPro)."),
        ("At least one project", counts.get("projects", 0) > 0, "Add a hands-on project."),
        ("Languages added", counts.get("languages", 0) > 0, "Add languages you speak."),
        ("Work or ID verification", counts.get("verifications", 0) > 0, "Verify your workplace or identity on LinkedIn."),
        ("Received a recommendation", counts.get("recommendations", 0) > 0, "Ask a manager or teammate."),
    ]
    return [(label, bool(done), fix) for label, done, fix in items]
