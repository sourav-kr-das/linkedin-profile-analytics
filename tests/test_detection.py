"""Datasets are recognised by name, then by content; zips are expanded safely."""
import io
import zipfile

from lpa.detection import MAX_MEMBERS, classify_by_headers, classify_by_name, expand, is_analytics_workbook


def _zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, t in files.items():
            z.writestr(n, t)
    return buf.getvalue()


def test_by_name_including_suffixes(sample_files):
    for name in sample_files:
        assert classify_by_name(name), name
    assert classify_by_name("Connections (1).csv") == "connections"
    assert classify_by_name("Jobs/Job Applications_1.csv") == "applications"
    assert classify_by_name("Totally_New.csv") is None


def test_by_content_when_renamed():
    assert classify_by_headers(["First Name", "Last Name", "URL", "Connected On"]) == "connections"
    assert classify_by_headers(["CONVERSATION ID", "FROM", "CONTENT", "FOLDER"]) == "messages"
    assert classify_by_headers(["Alpha", "Beta"]) is None


def test_expand_zip_and_plain_files():
    members, problems = expand("Export.zip", _zip({"Connections.csv": "a", "readme.txt": "x", "Jobs/Saved Jobs.csv": "b"}))
    assert sorted(m.file_name for m in members) == ["Connections.csv", "Saved Jobs.csv"] and not problems
    assert expand("Skills.csv", b"Name\nSQL\n")[0][0].file_name == "Skills.csv"
    assert expand("photo.png", b"x")[1]


def test_bad_zip_reported_not_raised():
    members, problems = expand("broken.zip", b"PK\x03\x04 broken")
    assert members == [] and problems


def test_zip_member_limit():
    members, problems = expand("big.zip", _zip({f"f{i}.csv": "a" for i in range(MAX_MEMBERS + 5)}))
    assert len(members) == MAX_MEMBERS and problems


def test_analytics_workbook_detection():
    assert is_analytics_workbook(["DISCOVERY", "ENGAGEMENT"])
    assert not is_analytics_workbook(["Sheet1"])
