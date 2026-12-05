"""CSV reading never raises and copes with LinkedIn's quirks."""
from lpa.readers import looks_binary, read_csv_bytes, read_excel_sheets


def test_skips_notes_preamble():
    r = read_csv_bytes(b'Notes:\n"A note"\n\nFirst Name,Last Name\nAnn,X\n')
    assert r.ok and r.headers == ["First Name", "Last Name"] and len(r.frame) == 1
    assert any("preamble" in n for n in r.notes)


def test_utf8_bom_and_cp1252():
    assert read_csv_bytes("\ufeffName\nCafé\n".encode("utf-8")).frame.iloc[0, 0] == "Café"
    r = read_csv_bytes("Name\nCafé\n".encode("cp1252"))
    assert r.ok and r.frame.iloc[0, 0] == "Café" and any("cp1252" in n for n in r.notes)


def test_quoted_newlines_and_commas():
    r = read_csv_bytes(b'FROM,CONTENT\nAnn,"Hello, world\nsecond line"\n')
    assert r.frame.loc[0, "CONTENT"].startswith("Hello, world")


def test_empty_unnamed_column_dropped():
    r = read_csv_bytes(b"A,B,\n1,2,\n")
    assert r.headers == ["A", "B"] and any("unnamed" in n for n in r.notes)


def test_empty_and_header_only_files():
    assert read_csv_bytes(b"").frame.empty
    r = read_csv_bytes(b"A,B\n")
    assert r.ok and r.frame.empty and r.headers == ["A", "B"]


def test_bad_rows_are_skipped_not_fatal():
    r = read_csv_bytes(b"A,B\n1,2\n3,4,5,6\n7,8\n")
    assert r.ok and len(r.frame) >= 2


def test_binary_content_is_unreadable():
    junk = bytes(range(256)) * 20
    assert looks_binary(junk)
    r = read_csv_bytes(junk)
    assert not r.ok and "binary" in r.error


def test_excel_bad_bytes_returns_error():
    sheets, err = read_excel_sheets(b"not an excel file")
    assert sheets == {} and err
