"""Generate a FAKE LinkedIn export (all 50 file types) for demos and tests.

    python scripts/generate_sample_data.py              # -> sample_data/

Creates:
  sample_data/Complete_LinkedInDataExport_12-04-2026.zip   every CSV, LinkedIn's real headers + date formats
  sample_data/Content_Analytics_SAMPLE.xlsx                 analytics workbook (DISCOVERY, ENGAGEMENT, ...)

No real people or personal data are included. ``build_files()`` is also used by the tests.
"""
from __future__ import annotations

import io
import random
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

TODAY = datetime(2026, 12, 4, 12, 0)
FIRST = ["Amit", "Riya", "Arjun", "Priya", "Rahul", "Ankita", "Vikram", "Sneha", "Neha", "Kunal", "Isha", "Rohan"]
LAST = ["Sharma", "Gupta", "Roy", "Singh", "Ghosh", "Iyer", "Mehta", "Paul", "Sen", "Das", "Nair", "Bose"]
COMPANIES = ["Accenture", "Cognizant", "TCS", "Infosys", "Snowflake", "Microsoft", "Amazon", "Google", "Flipkart",
             "Deloitte", "Razorpay", "Wipro", "Databricks", "Swiggy", "Capgemini"]
POSITIONS = ["Data Engineer", "Senior Software Engineer", "HR Business Partner", "Talent Acquisition Lead",
             "Technical Recruiter", "Engineering Manager", "Director of Data", "Data Analyst", "Cloud Architect",
             "Student", "Founder", "Snowflake Developer"]
ME = "Demo User"


def _rnd_dt(r: random.Random, days: int, start_days_ago: int = 0) -> datetime:
    return TODAY - timedelta(days=start_days_ago + r.randint(0, days), hours=r.randint(0, 23), minutes=r.randint(0, 59))


def _people(r, n):
    return [f"{r.choice(FIRST)} {r.choice(LAST)}" for _ in range(n)]


def build_files(seed: int = 42) -> dict[str, bytes]:
    """file name (as inside LinkedIn's archive) -> CSV bytes."""
    r = random.Random(seed)
    f: dict[str, pd.DataFrame] = {}
    # ------------------------------------------------------------- profile
    f["Profile.csv"] = pd.DataFrame([{
        "First Name": "Demo", "Last Name": "User", "Maiden Name": "", "Address": "Sample Street", "Birth Date": "Jan 1",
        "Headline": "Data Engineer | Snowflake | Python | AWS | dbt | Airflow",
        "Summary": "Data engineer building ELT pipelines with Snowflake, Snowpipe, Streams & Tasks and dbt on AWS. " * 3,
        "Industry": "Software Development", "Zip Code": "", "Geo Location": "Kolkata, West Bengal, India",
        "Twitter Handles": "", "Websites": "", "Instant Messengers": ""}])
    f["Profile Summary.csv"] = pd.DataFrame(columns=["Profile Summary"])
    f["Positions.csv"] = pd.DataFrame([
        {"Company Name": "Accenture", "Title": "Data Engineer", "Description": "Workday to Snowflake pipelines with Snowpipe, Streams and Tasks; dbt models; data quality checks.",
         "Location": "Kolkata", "Started On": "Nov 2026", "Finished On": ""},
        {"Company Name": "Cognizant", "Title": "Associate - Data Engineer", "Description": "PySpark and Snowflake ETL on AWS processing 100+ GB daily.",
         "Location": "Kolkata", "Started On": "Jul 2022", "Finished On": "Oct 2026"}])
    f["Education.csv"] = pd.DataFrame([{"School Name": "Demo University", "Start Date": "2018", "End Date": "2022",
                                        "Notes": "", "Degree Name": "B.Tech", "Activities": ""}])
    f["Skills.csv"] = pd.DataFrame({"Name": ["Snowflake", "SQL", "Python (Programming Language)", "Amazon Web Services (AWS)",
                                             "PySpark", "Airflow", "Data Modeling", "ETL", "dbt", "Git", "Apache Spark",
                                             "Data Warehousing", "AWS Glue", "Stored Procedures", "Communication"]})
    f["Endorsement_Received_Info.csv"] = pd.DataFrame([{
        "Endorsement Date": _rnd_dt(r, 800).strftime("%Y/%m/%d %H:%M:%S UTC"),
        "Skill Name": r.choice(["Snowflake", "SQL", "Python (Programming Language)"]), "Endorser First Name": r.choice(FIRST),
        "Endorser Last Name": r.choice(LAST), "Endorser Public Url": f"www.linkedin.com/in/sample-{i}",
        "Endorsement Status": "ACCEPTED"} for i in range(8)])
    f["Certifications.csv"] = pd.DataFrame([
        {"Name": "SnowPro Core Certification", "Url": "https://example.com/c1", "Authority": "Snowflake",
         "Started On": "Aug 2025", "Finished On": "Aug 2027", "License Number": "ABC123"},
        {"Name": "AWS Certified Cloud Practitioner", "Url": "", "Authority": "Amazon Web Services (AWS)",
         "Started On": "Aug 2023", "Finished On": "Aug 2026", "License Number": ""}])
    f["Courses.csv"] = pd.DataFrame({"Name": ["Data Structures", "DBMS"], "Number": ["", ""]})
    f["Projects.csv"] = pd.DataFrame([{"Title": "HR Policy Chat Agent", "Description": "Snowflake Cortex Search agent.",
                                       "Url": "", "Started On": "Nov 2026", "Finished On": ""}])
    f["Languages.csv"] = pd.DataFrame({"Name": ["English", "Bengali", "Hindi"],
                                       "Proficiency": ["Full professional", "Native or bilingual", "Professional working"]})
    f["Verifications.csv"] = pd.DataFrame([{"First name": "N/A", "Middle name": "N/A", "Last name": "N/A",
                                            "Verification type": "Work Verification", "Organization name": "Accenture",
                                            "Email address": "demo@example.com", "Country": "N/A", "State": "N/A",
                                            "City": "N/A", "Year of birth": "N/A", "Issuing authority": "N/A",
                                            "Document type": "N/A", "Verification service provider": "N/A",
                                            "Verified date": "2026-11-16", "Expiry date": "N/A"}])
    f["Private_identity_asset.csv"] = pd.DataFrame([{
        "Private Identity Asset Name": "resume.pdf",
        # PDF-extracted text separates categories with runs of spaces, like LinkedIn's real export
        "Private Identity Asset Raw Text": "DEMO USER DATA ENGINEER   TECHNICAL SKILLS Programming: Python, PySpark, SQL   "
                                           "Snowflake: Snowpipe, Streams & Tasks, Time Travel, Zero-Copy Cloning   "
                                           "Cloud: AWS S3, Glue, Lambda   Tools: Streamlit, Git   PROFESSIONAL EXPERIENCE ..."}])
    f["Topical_profile_inferences_alpha.csv"] = pd.DataFrame([
        {"ScoreType": "Knowledge", "Topic": t, "Value": v, "Type": "Low certainty / Medium match / High match"}
        for t, v in [("Cloud, Data & Infrastructure", "High match"), ("AI Tools & Applications", "Medium match")]])
    f["Inferences_about_you.csv"] = pd.DataFrame([
        {"Category": "Job search inferences", "Type of inference": "Interested in a new job",
         "Description": "Based on job searches in the past 30 days.", "Inference": "true"},
        {"Category": "Career inferences", "Type of inference": "Human resources professional",
         "Description": "Based on industry and headline.", "Inference": "No"}])
    f["Ad_Targeting.csv"] = pd.DataFrame([{
        "Member Age": "25 to 34", "Company Names": "Accenture", "Company Names.1": "Accenture",
        "Member Skills": "Snowflake; SQL; Apache Kafka; Terraform; Python", "Job Titles": "Data Engineer; Developer",
        "Member Interests": "Cloud Computing; Business Intelligence", "Job Seniorities": "Senior",
        "Years of Experience": "4 years", "Member Gender": "", "Company Industries": "Software Development"}])
    f["Ads Clicked.csv"] = pd.DataFrame([{"Ad clicked Date": _rnd_dt(r, 500).strftime("%Y/%m/%d %H:%M:%S UTC"),
                                          "Ad Title/Id": str(r.randint(10**8, 10**9))} for _ in range(40)])
    f["LAN Ads Engagement.csv"] = pd.DataFrame([{"Action": r.choice(["Impression"] * 9 + ["Click"]),
                                                 "Date": _rnd_dt(r, 200).strftime("%Y/%m/%d"), "Ad Title/Id": "",
                                                 "Page/App": r.choice(["news.example.com", "Example App", "video.example"])}
                                                for _ in range(30)])
    # ------------------------------------------------------------- network
    conns = []
    for i in range(300):
        conns.append({"First Name": r.choice(FIRST), "Last Name": r.choice(LAST), "URL": f"https://www.linkedin.com/in/sample-{i}",
                      "Email Address": "", "Company": r.choice(COMPANIES), "Position": r.choice(POSITIONS),
                      "Connected On": _rnd_dt(r, 1800).strftime("%d %b %Y")})
    f["Connections.csv"] = pd.DataFrame(conns)
    f["Invitations.csv"] = pd.DataFrame([{
        "From": ME if (o := r.random() < 0.3) else r.choice(FIRST), "To": r.choice(FIRST) if o else ME,
        "Sent At": "",
        "Message": "Hi, would like to connect" if r.random() < 0.1 else "",
        "Direction": "OUTGOING" if o else "INCOMING", "inviterProfileUrl": "", "inviteeProfileUrl": ""} for _ in range(60)])
    f["Company Follows.csv"] = pd.DataFrame([{"Organization": c, "Followed On": _rnd_dt(r, 900).strftime("%a %b %d %H:%M:%S GMT %Y")}
                                             for c in COMPANIES[:10]])
    f["Member_Follows.csv"] = pd.DataFrame([{"Date": _rnd_dt(r, 300).strftime("%Y-%m-%d %H:%M:%S"),
                                             "Status": r.choice(["Active"] * 6 + ["Unfollow"]), "FullName": n}
                                            for n in _people(r, 25)])
    f["Notes.csv"] = pd.DataFrame(columns=["Connection First Name", "Connection Last Name", "Connection Profile URL",
                                           "Note", "Created On", "Edited On"])
    # ------------------------------------------------------------- messages
    rows, hr = [], [f"{c['First Name']} {c['Last Name']}" for c in conns if "Recruit" in c["Position"] or "Talent" in c["Position"]][:6]
    for c in range(45):
        other = r.choice(hr + _people(r, 20))
        recruiter = other in hr or r.random() < 0.2
        start = r.randint(1, 500)
        for k in range(r.randint(1, 6)):
            frm = other if k % 2 == 0 else ME
            body = ("We have an opportunity for a Snowflake Data Engineer role. What is your notice period?"
                    if recruiter and frm == other else r.choice(["Thanks!", "Sure, let's catch up.", "Sounds good."]))
            rows.append({"CONVERSATION ID": f"conv-{c}", "CONVERSATION TITLE": "", "FROM": frm, "SENDER PROFILE URL": "",
                         "TO": ME if frm == other else other, "RECIPIENT PROFILE URLS": "",
                         "DATE": (TODAY - timedelta(days=start) + timedelta(hours=3 * k)).strftime("%Y-%m-%d %H:%M:%S UTC"),
                         "SUBJECT": "", "CONTENT": body, "FOLDER": r.choice(["INBOX"] * 5 + ["ARCHIVE"]), "ATTACHMENTS": ""})
    f["messages.csv"] = pd.DataFrame(rows)
    empty_msg = pd.DataFrame(columns=["CONVERSATION ID", "CONVERSATION TITLE", "FROM", "SENDER PROFILE URL", "TO",
                                      "RECIPIENT PROFILE URLS", "DATE", "SUBJECT", "CONTENT", "FOLDER"])
    for n in ("guide_messages.csv", "learning_coach_messages.csv", "learning_role_play_messages.csv"):
        f[n] = empty_msg
    f["LearningCoachMessages.csv"] = pd.DataFrame(columns=["No conversations found"])
    # ------------------------------------------------------------- jobs
    us = lambda d: f"{d.month}/{d.day}/{d.strftime('%y')}, {int(d.strftime('%I'))}:{d.strftime('%M %p')}"
    f["Invitations.csv"]["Sent At"] = [us(_rnd_dt(r, 300)) for _ in range(len(f["Invitations.csv"]))]
    f["Job Applications.csv"] = pd.DataFrame([{
        "Application Date": us(_rnd_dt(r, 200)), "Contact Email": "demo@example.com", "Contact Phone Number": "+91 9000000000",
        "Company Name": r.choice(COMPANIES), "Job Title": r.choice(["Data Engineer", "Snowflake Developer", "Data Engineer II"]),
        "Job Url": f"http://www.linkedin.com/jobs/view/{4000000000 + i}", "Resume Name": r.choice(["resume_v1.pdf", "resume_v2.pdf"]),
        "Question And Answers": ""} for i in range(25)])
    f["Saved Jobs.csv"] = pd.DataFrame([{"Saved Date": us(_rnd_dt(r, 200)), "Job Url": f"http://www.linkedin.com/jobs/view/{4000000015 + i}",
                                         "Job Title": r.choice(["Data Engineer", "Analytics Engineer"]), "Company Name": r.choice(COMPANIES)}
                                        for i in range(30)])
    f["SavedJobAlerts.csv"] = pd.DataFrame([{
        "ALERT_PARAMETERS": "{channels=[INAPP_NOTIFICATION, EMAIL], frequency=DAILY}",
        "QUERY_CONTEXT": "{keywords=" + kw + ", searchLocation={geo=1}, facets={workplaceTypes={selectedValues=[urn:li:workplaceType:2]}}}",
        "SAVED_SEARCH_ID": str(1000 + i)} for i, kw in enumerate(["Data Engineer", "Snowflake Developer"])])
    f["Job Seeker Preferences.csv"] = pd.DataFrame([{"Locations": "India", "Industries": "", "Company Employee Count": "",
                                                     "Preferred Job Types": "Full-time", "Job Titles": "Data Engineer | SQL Developer",
                                                     "Open To Recruiters": "Yes", "Dream Companies": "", "Phone Number": "",
                                                     "Profile Shared With Job Poster": "Yes", "Introduction Statement": "",
                                                     "Job Seeker Activity Level": "",
                                                     "Open Candidate Visibility": "PRIVATE", "Job Seeking Urgency Level": "ACTIVELY_SEEKING"}])
    f["Job Applicant Saved Answers.csv"] = pd.DataFrame([{"Question": "Mobile phone number", "Answer": "+91 9000000000"}])
    f["Job Applicant Saved Screening Question Responses.csv"] = pd.DataFrame([
        {"Question": q, "Answer": a} for q, a in [("How many years of work experience do you have with Snowflake?", "4"),
                                                  ("What is your current CTC?", "10"), ("City", "Kolkata"),
                                                  ("Are you comfortable working onsite?", "Yes")]])
    # ------------------------------------------------------------- activity
    iso = "%Y-%m-%d %H:%M:%S"
    f["Shares.csv"] = pd.DataFrame([{
        "Date": _rnd_dt(r, 360).strftime(iso), "ShareLink": f"https://www.linkedin.com/feed/update/urn%3Ali%3Ashare%3A{i}",
        "ShareCommentary": f"Snowflake tip #{i}: Streams and Tasks explained. hashtag#snowflake hashtag#dataengineering",
        "SharedUrl": "", "MediaUrl": "https://example.com/img" if r.random() < 0.4 else "", "Visibility": "MEMBER_NETWORK"}
        for i in range(30)])
    f["Comments.csv"] = pd.DataFrame([{"Date": _rnd_dt(r, 360).strftime(iso), "Link": "", "Message": "Great insight, thanks for sharing!"} for _ in range(50)])
    f["Reactions.csv"] = pd.DataFrame([{"Date": _rnd_dt(r, 360).strftime(iso), "Type": r.choice(["LIKE", "PRAISE", "EMPATHY", "INTEREST"]),
                                        "Link": f"https://www.linkedin.com/feed/update/urn:li:activity:{i}"} for i in range(150)])
    f["InstantReposts.csv"] = pd.DataFrame([{"Date": _rnd_dt(r, 360).strftime(iso), "Link": f"https://example.com/p{i}"} for i in range(8)])
    f["Votes.csv"] = pd.DataFrame([{"Date": _rnd_dt(r, 360).strftime(iso), "Link": f"https://example.com/v{i}",
                                    "OptionText": r.choice(["Snowflake", "Databricks", "Both"])} for i in range(10)])
    f["Saved_Items.csv"] = pd.DataFrame([{"savedItem": f"https://www.linkedin.com/feed/update/urn:li:activity:{9000 + i}",
                                          "CreatedTime": _rnd_dt(r, 360).strftime(iso)} for i in range(25)])
    f["SearchQueries.csv"] = pd.DataFrame([{"Time": _rnd_dt(r, 360).strftime("%Y/%m/%d %H:%M:%S UTC"),
                                            "Search Query": r.choice(["snowflake", "data engineer jobs", "dbt", "Riya Sharma",
                                                                      "recruiter snowflake", "pyspark interview"])} for _ in range(400)])
    f["Events.csv"] = pd.DataFrame([{"Event Name": "Data Summit", "Event Time": "Jul 31, 2026 03:00 PM - Jul 31, 2026 04:00 PM",
                                     "Status": "APPROVED", "External Url": ""}])
    f["Rich_Media.csv"] = pd.DataFrame([{
        "Date/Time": f"You uploaded a feed photo on {(d := _rnd_dt(r, 360)).strftime('%B')} {d.day}, {d.year} at {int(d.strftime('%I'))}:{d.strftime('%M %p')} (GMT)",
        "Media Description": "", "Media Link": "https://example.com/image"} for _ in range(12)])
    f["Learning.csv"] = pd.DataFrame([{
        "Content Title": t, "Content Description": "", "Content Type": "Course",
        "Content Last Watched Date (if viewed)": _rnd_dt(r, 700).strftime("%Y-%m-%d %H:%M UTC"),
        "Content Completed At (if completed)": _rnd_dt(r, 300).strftime("%Y-%m-%d %H:%M UTC") if r.random() < 0.3 else "N/A",
        "Content Saved": "false", "Notes taken on videos (if taken)": "N/A"}
        for t in ["Learning Snowflake", "Python for Data Engineering", "Apache Airflow Essential Training", "SQL Tips"]])
    # ------------------------------------------------------------- account
    f["Registration.csv"] = pd.DataFrame([{"Registered At": "9/20/20, 11:34 AM", "Registration Ip": "203.0.113.7", "Subscription Types": ""}])
    f["Email Addresses.csv"] = pd.DataFrame([{"Email Address": "demo.user@example.com", "Confirmed": "Yes", "Primary": "Yes", "Updated On": "Not Available"}])
    f["PhoneNumbers.csv"] = pd.DataFrame([{"Extension": "", "Number": "+91 9000000000", "Type": "Mobile"}])
    f["Whatsapp Phone Numbers.csv"] = pd.DataFrame([{"Number": "+91 9000000000", "Extension": "", "Is_WhatsApp_Number": "true"}])
    uas = ["Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
           "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile Safari/604.1"]
    f["Logins.csv"] = pd.DataFrame([{"Login Date": _rnd_dt(r, 600).strftime("%a %b %d %H:%M:%S UTC %Y"),
                                     "IP Address": f"198.51.100.{r.randint(1, 250)}", "User Agent": r.choice(uas), "Login Type": "Login"}
                                    for _ in range(12)])
    f["Security Challenges.csv"] = pd.DataFrame([{
        "Challenge Date": _rnd_dt(r, 900).strftime("%a %b %d %H:%M:%S UTC %Y"), "IP Address": f"198.51.100.{r.randint(1, 250)}",
        "User Agent": r.choice(uas), "Country": r.choice(["India"] * 8 + ["Australia", "Unknown"]),
        "Challenge Type": r.choice(["LINKEDIN_APP_CHALLENGE", "TWO_STEP_VERIFICATION", "EMAIL_PIN_CHALLENGE"])} for _ in range(25)])
    f["Receipts_v2.csv"] = pd.DataFrame([{"First Name": "Demo", "Last Name": "User", "Billing Country": "IN", "Postal Code": "700001",
                                          "Transaction Made At": "08/21/26 10:33 AM UTC", "Payment Method Type": "UPI",
                                          "Invoice Number": "INV0001", "Description": "Premium Career", "Tax Amount": "76.19",
                                          "Sub Total": "423.30", "Total Amount": "499.49", "Currency Code": "INR"}])
    out = {}
    for name, df in f.items():
        text = df.to_csv(index=False)
        if name == "Connections.csv":
            text = 'Notes:\n"Sample data - not real people."\n\n' + text
        out[name] = text.encode("utf-8")
    return out


def build_analytics_workbook(seed: int = 42) -> bytes:
    """A fake Content-analytics .xlsx laid out like LinkedIn's export."""
    r = random.Random(seed)
    dates = pd.date_range(TODAY - timedelta(days=89), periods=90)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf) as w:
        pd.DataFrame([["Overall Performance", "last 90 days"], ["Impressions", 52000], ["Members reached", 21000]]).to_excel(
            w, sheet_name="DISCOVERY", index=False, header=False)
        pd.DataFrame({"Date": dates.strftime("%m/%d/%Y"), "Impressions": [r.randint(100, 1500) for _ in dates],
                      "Engagements": [r.randint(5, 80) for _ in dates]}).to_excel(w, sheet_name="ENGAGEMENT", index=False)
        top = [["Maximum of 50 posts available", None, None, None, None, None, None], [None] * 7,
               ["Post URL", "Post publish date", "Engagements", None, "Post URL", "Post publish date", "Impressions"]]
        for i in range(10):
            u, d = f"https://www.linkedin.com/feed/update/urn:li:activity:{7000 + i}", dates[i * 8].strftime("%m/%d/%Y")
            top.append([u, d, r.randint(10, 150), None, u, d, r.randint(500, 9000)])
        pd.DataFrame(top).to_excel(w, sheet_name="TOP POSTS", index=False, header=False)
        fol = [["Total followers on 12/04/2026:", 1234], [None, None], ["Date", "New followers"]] + \
              [[d.strftime("%m/%d/%Y"), r.randint(0, 12)] for d in dates]
        pd.DataFrame(fol).to_excel(w, sheet_name="FOLLOWERS", index=False, header=False)
        dem = [["Top Demographics", "Value", "Percentage"], ["Job titles", "Data Engineer", 0.12],
               ["Job titles", "Technical Recruiter", 0.05], ["Locations", "Kolkata", 0.2], ["Locations", "Bengaluru", 0.18],
               ["Industries", "IT Services and IT Consulting", 0.4], ["Seniority", "Senior", 0.3], ["Seniority", "Entry", "< 1%"],
               ["Companies", "Accenture", 0.1], ["Companies", "Snowflake", 0.03]]
        pd.DataFrame(dem).to_excel(w, sheet_name="DEMOGRAPHICS", index=False, header=False)
    return buf.getvalue()


def build_archive(seed: int = 42) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, raw in build_files(seed).items():
            folder = "Jobs/" if name in ("Job Applications.csv", "Saved Jobs.csv", "SavedJobAlerts.csv",
                                         "Job Seeker Preferences.csv") else ""
            z.writestr(folder + name, raw)
    return buf.getvalue()


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "sample_data"
    out.mkdir(exist_ok=True)
    (out / "Complete_LinkedInDataExport_12-04-2026.zip").write_bytes(build_archive())
    (out / "Content_Analytics_SAMPLE.xlsx").write_bytes(build_analytics_workbook())
    print(f"Sample files written to {out}")


if __name__ == "__main__":
    main()
