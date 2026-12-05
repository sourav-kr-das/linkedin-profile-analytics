"""Schema registry: every LinkedIn export file the app knows about.

Why this exists
---------------
LinkedIn changes its exports from time to time: columns get renamed, removed
or added, and whole files disappear. If the analytics code read raw column
names directly, any of those changes would crash the app.

Instead, every file is *conformed* (see ``lpa.conform``) onto the canonical
columns declared here:

* Each dataset lists its canonical columns in snake_case (e.g. ``connected_on``).
* Each column can have ``aliases`` - other header spellings seen in exports.
* After conforming, **every canonical column always exists** (missing ones are
  filled with empty values), so analytics code can never hit a KeyError.
* Columns marked ``required`` are needed for the dataset's main statistics; if
  one disappears the dataset is reported as DEGRADED, but nothing crashes.
* Columns marked ``sensitive`` hold personal data (emails, phones, IPs, ...)
  and are masked in the user interface by default.

Adding support for a new file = adding one ``Dataset`` entry below.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Column kinds understood by lpa.conform
TEXT, DATE, NUMBER, URL = "text", "date", "number", "url"


@dataclass(frozen=True)
class Col:
    """One canonical column of a dataset."""

    name: str                       # canonical snake_case name used by the code
    kind: str = TEXT                # text | date | number | url
    aliases: tuple[str, ...] = ()   # other header spellings LinkedIn has used
    required: bool = False          # main statistics depend on it
    sensitive: bool = False         # personal data -> masked by default


@dataclass(frozen=True)
class Dataset:
    """One LinkedIn export file (or family of files with the same structure)."""

    key: str                        # internal id, e.g. "connections"
    title: str                      # human friendly name
    group: str                      # area of the app that uses it
    files: tuple[str, ...]          # file names (without extension), any case
    columns: tuple[Col, ...]
    merge: str = "snapshot"         # snapshot = newest export wins; history = combine + de-duplicate
    dedupe: tuple[str, ...] = ()    # canonical columns that identify one record (history only)
    sensitive: bool = False         # the whole dataset is personal (e.g. resume text)
    dynamic: bool = False           # columns vary by design (extra columns are not warnings)
    used_by: str = ""               # where the data is shown in the app
    signature: tuple[str, ...] = field(default=())  # headers that identify the file by content

    # -- helpers -------------------------------------------------------------
    @property
    def column_names(self) -> list[str]:
        """Canonical column names in declaration order."""
        return [c.name for c in self.columns]

    @property
    def required_columns(self) -> list[str]:
        """Columns the dataset's main statistics depend on."""
        return [c.name for c in self.columns if c.required]

    @property
    def date_columns(self) -> list[str]:
        """Columns parsed as dates."""
        return [c.name for c in self.columns if c.kind == DATE]

    @property
    def sensitive_columns(self) -> list[str]:
        """Columns holding personal data (masked by default)."""
        return [c.name for c in self.columns if c.sensitive]


def normalize_header(text: str) -> str:
    """'Content Last Watched Date (if viewed)' -> 'content last watched date if viewed'.

    Lower-case, punctuation/underscores become spaces, repeated spaces collapse.
    Used so that small spelling changes in headers still match.
    """
    text = re.sub(r"\.\d+$", "", str(text))          # pandas duplicate suffix: 'Company Names.1'
    text = re.sub(r"[^0-9a-zA-Z]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def header_variants(text: str) -> set[str]:
    """All normalized spellings of a header: as-is and with camelCase split.

    'ShareLink' -> {'sharelink', 'share link'}; 'inviterProfileUrl' -> {..., 'inviter profile url'}.
    """
    plain = normalize_header(text)
    camel = normalize_header(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", re.sub(r"\.\d+$", "", str(text))))
    return {v for v in (plain, camel) if v}


def normalize_file_stem(name: str) -> str:
    """'Jobs/Job Applications (1).csv' -> 'job applications'."""
    stem = str(name).replace("\\", "/").rsplit("/", 1)[-1]
    stem = stem.rsplit(".", 1)[0] if "." in stem else stem
    stem = re.sub(r"\s*\(\d+\)$", "", stem)            # browser duplicate suffix "(1)"
    stem = re.sub(r"_\d+$", "", stem)                  # LinkedIn split files "_1", "_2"
    return normalize_header(stem)


# --------------------------------------------------------------------------- #
#  Re-usable column groups                                                     #
# --------------------------------------------------------------------------- #
_MESSAGE_COLUMNS = (
    Col("conversation_id", required=True),
    Col("conversation_title"),
    Col("from", required=True),
    Col("sender_profile_url", URL),
    Col("to"),
    Col("recipient_profile_urls", URL),
    Col("date", DATE, required=True),
    Col("subject"),
    Col("content", sensitive=True),
    Col("folder"),
    Col("attachments"),
)

# --------------------------------------------------------------------------- #
#  The registry                                                                #
# --------------------------------------------------------------------------- #
DATASETS: tuple[Dataset, ...] = (
    # ---------------------------------------------------------------- profile
    Dataset("profile", "Profile", "Profile", ("profile",), (
        Col("first_name", required=True), Col("last_name"), Col("maiden_name", sensitive=True),
        Col("address", sensitive=True), Col("birth_date", sensitive=True), Col("headline", required=True),
        Col("summary"), Col("industry"), Col("zip_code", sensitive=True), Col("geo_location"),
        Col("twitter_handles"), Col("websites"), Col("instant_messengers", sensitive=True),
    ), used_by="Overview, My profile", signature=("first name", "headline", "summary")),
    Dataset("profile_summary", "Profile summary", "Profile", ("profile summary",), (
        Col("profile_summary"),), used_by="My profile"),
    Dataset("positions", "Positions", "Profile", ("positions",), (
        Col("company_name", aliases=("company",), required=True), Col("title", required=True),
        Col("description"), Col("location"), Col("started_on", DATE, required=True), Col("finished_on", DATE),
    ), used_by="My profile > Career", signature=("company name", "title", "started on")),
    Dataset("education", "Education", "Profile", ("education",), (
        Col("school_name", required=True), Col("start_date", DATE), Col("end_date", DATE), Col("notes"),
        Col("degree_name"), Col("activities"),
    ), used_by="My profile > Career", signature=("school name", "degree name")),
    Dataset("skills", "Skills", "Profile", ("skills",), (
        Col("name", aliases=("skill", "skill name"), required=True),), used_by="My profile > Skills"),
    Dataset("endorsements", "Endorsements received", "Profile", ("endorsement received info",), (
        Col("endorsement_date", DATE), Col("skill_name", required=True), Col("endorser_first_name"),
        Col("endorser_last_name"), Col("endorser_public_url", URL), Col("endorsement_status"),
    ), merge="history", dedupe=("skill_name", "endorser_public_url", "endorser_first_name", "endorser_last_name"),
        used_by="My profile > Skills"),
    Dataset("certifications", "Certifications", "Profile", ("certifications",), (
        Col("name", required=True), Col("url", URL), Col("authority"), Col("started_on", DATE),
        Col("finished_on", DATE), Col("license_number", sensitive=True),
    ), used_by="My profile > Learning & credentials"),
    Dataset("courses", "Courses", "Profile", ("courses",), (Col("name", required=True), Col("number")),
            used_by="My profile > Learning & credentials"),
    Dataset("projects", "Projects", "Profile", ("projects",), (
        Col("title", required=True), Col("description"), Col("url", URL), Col("started_on", DATE),
        Col("finished_on", DATE),
    ), used_by="My profile > Projects"),
    Dataset("languages", "Languages", "Profile", ("languages",), (
        Col("name", required=True), Col("proficiency"),), used_by="My profile > Projects"),
    Dataset("recommendations", "Recommendations received", "Profile", ("recommendations received",), (
        Col("first_name"), Col("last_name"), Col("company"), Col("job_title"), Col("text", required=True),
        Col("creation_date", DATE), Col("status"),
    ), used_by="My profile > Summary"),
    Dataset("verifications", "Verifications", "Profile", ("verifications",), (
        Col("verification_type", required=True), Col("organization_name"), Col("email_address", sensitive=True),
        Col("country"), Col("verified_date", DATE), Col("expiry_date", DATE),
        Col("verification_service_provider"), Col("document_type", sensitive=True),
        Col("issuing_authority", sensitive=True), Col("first_name", sensitive=True),
        Col("middle_name", sensitive=True), Col("last_name", sensitive=True), Col("state", sensitive=True),
        Col("city", sensitive=True), Col("year_of_birth", sensitive=True),
    ), used_by="My profile > Summary"),
    Dataset("resume", "Resume text", "Profile", ("private identity asset",), (
        Col("private_identity_asset_name", sensitive=True),
        Col("private_identity_asset_raw_text", required=True, sensitive=True),
    ), sensitive=True, used_by="My profile > Skills (resume vs profile)"),
    Dataset("topical_inferences", "Topic expertise (inferred)", "Ads", ("topical profile inferences alpha",), (
        Col("score_type"), Col("topic", required=True), Col("value"), Col("type"),
    ), used_by="How LinkedIn sees you"),
    Dataset("inferences", "Inferences about you", "Ads", ("inferences about you",), (
        Col("category", required=True), Col("type_of_inference", required=True), Col("description"),
        Col("inference"),
    ), used_by="How LinkedIn sees you"),
    Dataset("ad_targeting", "Ad targeting profile", "Ads", ("ad targeting",), (
        Col("member_skills"), Col("job_titles"), Col("member_interests"), Col("company_industries"),
        Col("job_seniorities"), Col("years_of_experience"), Col("member_age", sensitive=True),
        Col("member_gender", sensitive=True),
    ), dynamic=True, used_by="How LinkedIn sees you"),
    Dataset("ads_clicked", "Ads clicked", "Ads", ("ads clicked",), (
        Col("ad_clicked_date", DATE, required=True), Col("ad_title_id", aliases=("ad title id",)),
    ), merge="history", dedupe=("ad_clicked_date", "ad_title_id"), used_by="How LinkedIn sees you > Ads"),
    Dataset("lan_ads", "Ads seen outside LinkedIn", "Ads", ("lan ads engagement",), (
        Col("action", required=True), Col("date", DATE, required=True), Col("ad_title_id"), Col("page_app"),
    ), merge="history", dedupe=("action", "date", "ad_title_id", "page_app"),
        used_by="How LinkedIn sees you > Ads"),

    # ---------------------------------------------------------------- network
    Dataset("connections", "Connections", "Network", ("connections",), (
        Col("first_name", required=True), Col("last_name"), Col("url", URL, aliases=("profile url",)),
        Col("email_address", sensitive=True), Col("company"), Col("position"),
        Col("connected_on", DATE, required=True),
    ), used_by="Network, Job search", signature=("first name", "connected on")),
    Dataset("invitations", "Invitations", "Network", ("invitations",), (
        Col("from"), Col("to"), Col("sent_at", DATE, required=True), Col("message"),
        Col("direction", required=True), Col("inviter_profile_url", URL), Col("invitee_profile_url", URL),
    ), merge="history", dedupe=("from", "to", "sent_at"), used_by="Network > Invitations"),
    Dataset("company_follows", "Companies followed", "Network", ("company follows",), (
        Col("organization", required=True), Col("followed_on", DATE),
    ), used_by="Network > Following"),
    Dataset("member_follows", "People followed", "Network", ("member follows",), (
        Col("date", DATE), Col("status"), Col("full_name", required=True),
    ), used_by="Network > Following"),
    Dataset("notes", "Notes on connections", "Network", ("notes",), (
        Col("connection_first_name"), Col("connection_last_name"), Col("connection_profile_url", URL),
        Col("note", required=True, sensitive=True), Col("created_on", DATE), Col("edited_on", DATE),
    ), used_by="Network"),

    # ---------------------------------------------------------------- messages
    Dataset("messages", "Messages", "Messages", ("messages",), _MESSAGE_COLUMNS, merge="history",
            dedupe=("conversation_id", "from", "date", "content"), used_by="Messages, Job search",
            signature=("conversation id", "from", "content", "folder")),
    Dataset("assistant_messages", "AI assistant & coach messages", "Messages",
            ("guide messages", "learning coach messages", "learning role play messages", "learningcoachmessages"),
            _MESSAGE_COLUMNS, merge="history", dedupe=("conversation_id", "from", "date", "content"),
            used_by="Messages > Overview"),

    # ---------------------------------------------------------------- jobs
    Dataset("applications", "Job applications", "Jobs", ("job applications",), (
        Col("application_date", DATE, required=True), Col("contact_email", sensitive=True),
        Col("contact_phone_number", sensitive=True), Col("company_name", required=True), Col("job_title"),
        Col("job_url", URL), Col("resume_name"), Col("question_and_answers", sensitive=True),
    ), merge="history", dedupe=("job_url", "application_date"), used_by="Job search",
        signature=("application date", "company name", "job title")),
    Dataset("saved_jobs", "Saved jobs", "Jobs", ("saved jobs",), (
        Col("saved_date", DATE), Col("job_url", URL, required=True), Col("job_title"), Col("company_name"),
    ), merge="history", dedupe=("job_url",), used_by="Job search"),
    Dataset("job_alerts", "Job alerts", "Jobs", ("savedjobalerts", "saved job alerts"), (
        Col("alert_parameters"), Col("query_context", required=True), Col("saved_search_id"),
    ), used_by="Job search > Alerts & preferences"),
    Dataset("job_preferences", "Job seeker preferences", "Jobs", ("job seeker preferences",), (
        Col("locations"), Col("industries"), Col("company_employee_count"), Col("preferred_job_types"),
        Col("job_titles"), Col("open_to_recruiters"), Col("dream_companies"),
        Col("profile_shared_with_job_poster"), Col("introduction_statement"),
        Col("phone_number", sensitive=True), Col("job_seeker_activity_level"),
        Col("open_candidate_visibility"), Col("job_seeking_urgency_level"),
    ), dynamic=True, used_by="Job search > Alerts & preferences"),
    Dataset("saved_answers", "Saved application answers", "Jobs", ("job applicant saved answers",), (
        Col("question", required=True), Col("answer", sensitive=True),
    ), used_by="Job search > Screening answers"),
    Dataset("screening_answers", "Screening question answers", "Jobs",
            ("job applicant saved screening question responses",), (
                Col("question", required=True), Col("answer", sensitive=True),
            ), used_by="Job search > Screening answers"),

    # ---------------------------------------------------------------- activity
    Dataset("shares", "Your posts", "Activity", ("shares",), (
        Col("date", DATE, required=True), Col("share_link", URL), Col("share_commentary"),
        Col("shared_url", URL), Col("media_url", URL), Col("visibility"),
    ), merge="history", dedupe=("share_link", "date"), used_by="Activity > Posts",
        signature=("sharelink", "sharecommentary")),
    Dataset("comments", "Your comments", "Activity", ("comments",), (
        Col("date", DATE, required=True), Col("link", URL), Col("message"),
    ), merge="history", dedupe=("date", "link", "message"), used_by="Activity"),
    Dataset("reactions", "Your reactions", "Activity", ("reactions",), (
        Col("date", DATE, required=True), Col("type"), Col("link", URL),
    ), merge="history", dedupe=("date", "link", "type"), used_by="Activity"),
    Dataset("reposts", "Your reposts", "Activity", ("instantreposts", "instant reposts"), (
        Col("date", DATE, required=True), Col("link", URL),
    ), merge="history", dedupe=("date", "link"), used_by="Activity"),
    Dataset("votes", "Poll votes", "Activity", ("votes",), (
        Col("date", DATE, required=True), Col("link", URL), Col("option_text"),
    ), merge="history", dedupe=("date", "link"), used_by="Activity"),
    Dataset("saved_items", "Saved posts", "Activity", ("saved items",), (
        Col("saved_item", URL, required=True), Col("created_time", DATE),
    ), merge="history", dedupe=("saved_item",), used_by="Activity"),
    Dataset("search_queries", "Searches", "Activity", ("searchqueries", "search queries"), (
        Col("time", DATE, required=True), Col("search_query", required=True),
    ), merge="history", dedupe=("time", "search_query"), used_by="Activity > Searches"),
    Dataset("events", "Events", "Activity", ("events",), (
        Col("event_name", required=True), Col("event_time", DATE), Col("status"), Col("external_url", URL),
    ), merge="history", dedupe=("event_name", "event_time"), used_by="Activity"),
    Dataset("rich_media", "Media uploads", "Activity", ("rich media",), (
        Col("date_time", DATE, required=True), Col("media_description"), Col("media_link", URL),
    ), merge="history", dedupe=("date_time", "media_link"), used_by="Activity"),

    # ---------------------------------------------------------------- learning
    Dataset("learning", "LinkedIn Learning", "Learning", ("learning",), (
        Col("content_title", required=True), Col("content_description"), Col("content_type"),
        Col("content_last_watched_date", DATE, aliases=("content last watched date if viewed",)),
        Col("content_completed_at", DATE, aliases=("content completed at if completed",)),
        Col("content_saved"), Col("notes_taken", aliases=("notes taken on videos if taken",)),
    ), used_by="Learning"),

    # ---------------------------------------------------------------- account
    Dataset("registration", "Registration", "Account", ("registration",), (
        Col("registered_at", DATE, required=True), Col("registration_ip", sensitive=True),
        Col("subscription_types"),
    ), used_by="Account & security"),
    Dataset("emails", "Email addresses", "Account", ("email addresses",), (
        Col("email_address", required=True, sensitive=True), Col("confirmed"), Col("primary"), Col("updated_on"),
    ), used_by="Account & security"),
    Dataset("phones", "Phone numbers", "Account", ("phonenumbers", "phone numbers"), (
        Col("extension"), Col("number", required=True, sensitive=True), Col("type"),
    ), used_by="Account & security"),
    Dataset("whatsapp", "WhatsApp numbers", "Account", ("whatsapp phone numbers",), (
        Col("number", required=True, sensitive=True), Col("extension"), Col("is_whatsapp_number"),
    ), used_by="Account & security"),
    Dataset("logins", "Logins", "Account", ("logins",), (
        Col("login_date", DATE, required=True), Col("ip_address", sensitive=True), Col("user_agent"),
        Col("login_type"),
    ), merge="history", dedupe=("login_date", "ip_address"), used_by="Account & security"),
    Dataset("security_challenges", "Security challenges", "Account", ("security challenges",), (
        Col("challenge_date", DATE, required=True), Col("ip_address", sensitive=True), Col("user_agent"),
        Col("country"), Col("challenge_type"),
    ), merge="history", dedupe=("challenge_date", "ip_address", "challenge_type"),
        used_by="Account & security"),
    Dataset("receipts", "Payments", "Account", ("receipts v2", "receipts"), (
        Col("first_name", sensitive=True), Col("last_name", sensitive=True), Col("billing_country"),
        Col("postal_code", sensitive=True), Col("transaction_made_at", DATE, required=True),
        Col("payment_method_type"), Col("invoice_number", sensitive=True), Col("description"),
        Col("tax_amount", NUMBER), Col("sub_total", NUMBER), Col("total_amount", NUMBER, required=True),
        Col("currency_code"),
    ), merge="history", dedupe=("invoice_number", "transaction_made_at"), used_by="Account & security"),
)

#: Datasets produced from LinkedIn's *analytics* Excel export (one workbook -> several tables).
ANALYTICS_DATASETS: tuple[Dataset, ...] = (
    Dataset("analytics_daily", "Analytics: daily performance", "Analytics", (), (
        Col("date", DATE, required=True), Col("impressions", NUMBER), Col("engagements", NUMBER),
    ), merge="history", dedupe=("date",), used_by="Content performance"),
    Dataset("analytics_followers", "Analytics: new followers", "Analytics", (), (
        Col("date", DATE, required=True), Col("new_followers", NUMBER),
    ), merge="history", dedupe=("date",), used_by="Content performance"),
    Dataset("analytics_posts", "Analytics: top posts", "Analytics", (), (
        Col("post_url", URL, required=True), Col("post_publish_date", DATE), Col("impressions", NUMBER),
        Col("engagements", NUMBER),
    ), merge="history", dedupe=("post_url",), used_by="Content performance"),
    Dataset("analytics_demographics", "Analytics: audience", "Analytics", (), (
        Col("category", required=True), Col("value", required=True), Col("percentage", NUMBER),
    ), used_by="Content performance"),
)

ALL_DATASETS: tuple[Dataset, ...] = DATASETS + ANALYTICS_DATASETS
REGISTRY: dict[str, Dataset] = {d.key: d for d in ALL_DATASETS}

#: file stem (normalized) -> dataset key
FILE_INDEX: dict[str, str] = {normalize_header(f): d.key for d in DATASETS for f in d.files}


def get(key: str) -> Dataset:
    """Return the dataset spec for ``key`` (KeyError for unknown keys is a programming error)."""
    return REGISTRY[key]
