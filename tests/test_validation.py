import pytest

from backend.validation import FIELDS, InvalidFile, records, safe_cell, validate

ROW = ["Ana", "Lee", "29-02-2000", "F", "0123456789", "", "Ops", "Lead", "01-01-2020"]
HEADER = ",".join(FIELDS) + "\n"


@pytest.mark.parametrize("field", set(FIELDS) - {"email"})
def test_mandatory(field):
    row = ROW.copy()
    row[FIELDS.index(field)] = "  "
    assert validate(row)[1] == [f"{field} is required"]


@pytest.mark.parametrize(
    "field,bad",
    [
        ("dob", "29-02-1900"),
        ("dob", "1-01-2001"),
        ("date_of_joining", "2020-01-01"),
        ("mobile", "123456789"),
        ("mobile", "１２３４５６７８９０"),
        ("mobile", "+123456789"),
        ("gender", "f"),
        ("gender", "X"),
    ],
)
def test_formats(field, bad):
    row = ROW.copy()
    row[FIELDS.index(field)] = bad
    assert validate(row)[1][0].startswith(field)


def test_identity():
    employee, errors = validate(ROW)
    assert not errors
    changed = ROW.copy()
    changed[0], changed[1], changed[5] = "  ANA", "lee ", "new@example.test"
    assert validate(changed)[0]["identity_key"] == employee["identity_key"]
    changed[4] = "1234567890"
    assert validate(changed)[0]["identity_key"] != employee["identity_key"]


def test_physical_lines_and_bom():
    content = (HEADER + '"a\nb",c\r\nx,y').encode("utf-8-sig")
    assert list(records(content)) == [(2, ["a\nb", "c"]), (4, ["x", "y"])]


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"no,header",
        b"\xff",
        (HEADER + '"unfinished').encode(),
        (HEADER + "a\0").encode(),
    ],
)
def test_bad_files(content):
    with pytest.raises(InvalidFile):
        list(records(content))


@pytest.mark.parametrize("value", ["=1", " +3", "-4", "@cmd", "\ttext"])
def test_report_escaping(value):
    assert safe_cell(value) == "'" + value
