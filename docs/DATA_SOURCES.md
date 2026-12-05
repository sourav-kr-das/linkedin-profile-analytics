# Data sources

## Download your data from LinkedIn
| Export | Steps |
|---|---|
| **Data archive (.zip)** | Me → Settings & Privacy → Data privacy → *Get a copy of your data*. The *Basic* archive comes first; the *complete* one (Connections, Invitations, Shares, Jobs…) follows by email. |
| **Content analytics (.xlsx)** | Profile → Analytics → Show all → *Content analytics* → period → **Export**. Monthly exports are merged into one history. |

Upload the whole `.zip` as it is — no need to unzip.

## Every file and where it is used
The app knows **50 files**; the full registry is in `lpa/schema.py` and the in-app list is in
**🩺 Data health**.

| Area | Files |
|---|---|
| 🪪 My profile | Profile, Profile Summary, Positions, Education, Skills, Endorsement_Received_Info, Certifications, Courses, Projects, Languages, Recommendations_Received, Verifications, Private_identity_asset (resume text) |
| 👥 Network | Connections, Invitations, Company Follows, Member_Follows, Notes |
| 💬 Messages | messages, guide_messages, learning_coach_messages, learning_role_play_messages, LearningCoachMessages |
| 💼 Job search | Job Applications, Saved Jobs, SavedJobAlerts, Job Seeker Preferences, Job Applicant Saved Answers, Job Applicant Saved Screening Question Responses |
| 📣 Activity | Shares, Comments, Reactions, InstantReposts, Votes, Saved_Items, SearchQueries, Events, Rich_Media |
| 📈 Content performance | analytics .xlsx (DISCOVERY, ENGAGEMENT, TOP POSTS, FOLLOWERS, DEMOGRAPHICS) |
| 🎓 Learning | Learning |
| 🧠 How LinkedIn sees you | Ad_Targeting, Inferences_about_you, Topical_profile_inferences_alpha, Ads Clicked, LAN Ads Engagement |
| 🔒 Account & security | Registration, Email Addresses, PhoneNumbers, Whatsapp Phone Numbers, Logins, Security Challenges, Receipts_v2 |

## Repeated exports
- Profile-type files (profile, skills, positions…) → the **newest export** wins.
- History files (messages, reactions, searches…) → **combined**, duplicates removed by key columns
  (dates compared to the minute, text case-insensitive).
- Connections → newest export decides who is connected; Company/Position blanks are filled from
  older exports of the same person.
- Identical files (same name + content, e.g. a re-downloaded copy) are stored once.

The **🩺 Data health → Merging & duplicates** section shows rows read vs. kept for every dataset.
