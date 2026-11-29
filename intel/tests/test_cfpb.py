"""The CFPB loader, tested offline on small fake archive exports shaped like the real ones."""

from __future__ import annotations

import csv
import gzip
import io
import json
import zipfile
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from intel import cfpb
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)
HEADER = [
    "Date received", "Product", "Sub-product", "Issue", "Sub-issue",
    "Consumer complaint narrative", "Company public response", "Company", "State", "ZIP code",
    "Tags", "Submitted via", "Date sent to company", "Company response to consumer",
    "Timely response?", "Complaint ID",
]  # fmt: skip
MONEY = "Money transfer, virtual currency, or money service"
CHECKING = "Checking or savings account"


def row(
    cid: str,
    *,
    product: str = MONEY,
    issue: str = "Fraud or scam",
    story: str = "I was scammed",
    received: str = "2025-03-10",
    response: str = "Closed with explanation",
) -> dict[str, str]:
    return {
        "Date received": received, "Product": product, "Sub-product": "", "Issue": issue,
        "Sub-issue": "", "Consumer complaint narrative": story, "Company public response": "",
        "Company": "Example Bank", "State": "TX", "ZIP code": "762XX", "Tags": "",
        "Submitted via": "Web", "Date sent to company": received,
        "Company response to consumer": response, "Timely response?": "Yes", "Complaint ID": cid,
    }  # fmt: skip


def make_zip(rows: list[dict[str, str]], header: list[str] = HEADER, members: int = 1) -> bytes:
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=header, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for i in range(members):
            z.writestr(f"export_{i}.csv", text.getvalue())
    return buffer.getvalue()


class FakeArchive:
    """Serves a fake ZIP per export name, like files.consumerfinance.gov would."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files
        self.calls: list[str] = []

    def __call__(self, url: str) -> Iterator[bytes]:
        self.calls.append(url)
        yield self.files[url.rsplit("/", 1)[-1]]


def read_clean(data_dir: Path) -> list[dict[str, str]]:
    with gzip.open(data_dir / cfpb.CLEAN_DIR / cfpb.CLEAN_FILE, "rt", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.mark.parametrize(
    ("product", "issue", "expected"),
    [
        (MONEY, "Fraud or scam", True),
        (MONEY, "Other transaction problem", True),  # whole product is in scope
        ("Prepaid card", "Trouble using the card", True),
        (CHECKING, "Problem with a lender or other company charging your account", True),
        (CHECKING, "Problem caused by your funds being low", False),  # overdraft fees
        ("Credit card", "Problem with a purchase shown on your statement", True),
        ("Credit card", "Fees or interest", False),
        ("Mortgage", "Trouble during payment process", False),
    ],
)
def test_scope_keeps_only_scam_relevant_products_and_issues(
    product: str, issue: str, expected: bool
) -> None:
    assert cfpb.in_scope(product, issue) is expected


@pytest.mark.parametrize(
    ("kwargs", "kept"),
    [
        ({}, True),
        ({"story": ""}, False),  # no story: nothing to classify
        ({"received": "2023-08-31"}, False),  # day before the window
        ({"received": "2023-09-01"}, True),  # first day
        ({"received": "2026-08-14"}, True),  # last day stories were published
        ({"received": "2026-08-15"}, False),
        ({"received": "not a date"}, False),
        ({"product": "Mortgage"}, False),
    ],
)
def test_keep_rules(kwargs: dict[str, str], kept: bool) -> None:
    raw = row("1", **kwargs)
    ours = {mine: raw[theirs] for theirs, mine in cfpb.COLUMNS.items()}
    assert cfpb.keep(ours) is kept


def test_load_end_to_end(tmp_path: Path) -> None:
    exports = ("CCDB_Export_A.zip", "CCDB_Export_B.zip")
    long_story = "XXXX " * 40_000  # 200 KB: beyond the csv module's default field limit
    net = FakeArchive(
        {
            exports[0]: make_zip(
                [
                    row("10", received="2025-01-05"),
                    row("11", story=""),  # dropped: no story
                    row("12", product="Mortgage"),  # dropped: out of scope
                    row("13", response="In progress", received="2025-02-01"),
                    row("14", story=long_story, received="2024-06-30"),
                ]
            ),
            # Complaint 13 again in the later export with its final response: the later one wins.
            exports[1]: make_zip(
                [row("13", response="Closed with monetary relief", received="2025-02-01")]
            ),
        }
    )
    summary = cfpb.load(tmp_path, now=TUESDAY, fetch=net, exports=exports)

    rows = read_clean(tmp_path)
    assert [r["complaint_id"] for r in rows] == ["14", "10", "13"]  # sorted by date received
    assert tuple(rows[0]) == cfpb.OUTPUT_COLUMNS  # only our columns; no ZIP code
    assert len(rows[0]["narrative"]) == len(long_story.strip())
    assert rows[2]["company_response"] == "Closed with monetary relief"
    assert rows[2]["source_export"] == exports[1]

    assert (summary.rows_read, summary.rows_kept, summary.duplicates_dropped) == (6, 3, 1)
    assert summary.by_month == {"2024-06": 1, "2025-01": 1, "2025-02": 1}
    assert summary.by_export == {exports[0]: 2, exports[1]: 1}
    assert len(summary.sources) == 2
    assert all(s.licence == cfpb.LICENCE for s in summary.sources)

    saved = json.loads((tmp_path / cfpb.CLEAN_DIR / cfpb.SUMMARY_FILE).read_text(encoding="utf-8"))
    assert saved["rows_kept"] == 3
    assert "narrative" not in json.dumps(saved)  # the summary carries counts, never story text
    assert "I was scammed" not in json.dumps(saved)


def test_second_run_reuses_downloads(tmp_path: Path) -> None:
    net = FakeArchive({"CCDB_Export_A.zip": make_zip([row("1")])})
    cfpb.load(tmp_path, now=TUESDAY, fetch=net, exports=("CCDB_Export_A.zip",))
    cfpb.load(tmp_path, now=TUESDAY, fetch=net, exports=("CCDB_Export_A.zip",))
    assert len(net.calls) == 1


def test_missing_columns_are_reported(tmp_path: Path) -> None:
    header = [h for h in HEADER if h != "Consumer complaint narrative"]
    net = FakeArchive({"CCDB_Export_A.zip": make_zip([row("1")], header=header)})
    with pytest.raises(cfpb.ArchiveFormatError, match="missing columns"):
        cfpb.load(tmp_path, now=TUESDAY, fetch=net, exports=("CCDB_Export_A.zip",))


def test_unexpected_zip_contents_are_reported(tmp_path: Path) -> None:
    net = FakeArchive({"CCDB_Export_A.zip": make_zip([row("1")], members=2)})
    with pytest.raises(cfpb.ArchiveFormatError, match="expected one CSV"):
        cfpb.load(tmp_path, now=TUESDAY, fetch=net, exports=("CCDB_Export_A.zip",))


def test_command_line_skips_politely_in_a_quiet_window(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cfpb.main(["--data-dir", str(tmp_path)], now=MONDAY_MORNING)
    assert code == 0
    assert "CFPB loader not started" in capsys.readouterr().out
    assert not (tmp_path / "raw").exists()


def test_command_line_runs_and_reports(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    net = FakeArchive({name: make_zip([row(str(i))]) for i, name in enumerate(cfpb.EXPORTS)})
    assert cfpb.main(["--data-dir", str(tmp_path)], now=TUESDAY, fetch=net) == 0
    out = capsys.readouterr().out
    assert f"kept {len(cfpb.EXPORTS)} scam-relevant ones" in out
    assert len(net.calls) == len(cfpb.EXPORTS)


def test_the_export_list_covers_the_window_without_gaps() -> None:
    numbers = [int(name.split("_")[2]) for name in cfpb.EXPORTS]
    assert numbers == list(range(5, 22))  # exports 5..21: September 2023 to August 2026


# --- Campaign templates ----------------------------------------------------------------------

LETTER = (
    "I am filing a complaint against Example Pay due to inadequate customer service and unfair "
    "practices. My account was restricted and the company has not resolved my dispute despite "
    "several requests over many weeks, which has caused me real hardship and loss of funds."
)


def _rows(stories: list[str]) -> list[dict[str, str]]:
    return [{"narrative": s, "date_received": "2025-01-10"} for s in stories]


def test_twenty_copies_of_a_letter_are_marked_as_one_template() -> None:
    rows = _rows([LETTER] * 20 + ["My card was stolen at a gas station."])
    cfpb.mark_templates(rows)
    assert [r["template"] for r in rows] == ["yes"] * 20 + ["no"]
    assert len({r["template_group"] for r in rows[:20]}) == 1
    assert rows[20]["template_group"] == ""


def test_nineteen_copies_are_not_a_template() -> None:
    rows = _rows([LETTER] * 19)
    cfpb.mark_templates(rows)
    assert {r["template"] for r in rows} == {"no"}


def test_masks_numbers_and_spacing_do_not_hide_a_copy() -> None:
    variants = [LETTER.replace("weeks", f"weeks (ref XXXX{i:04d})  ") for i in range(20)]
    rows = _rows(variants)
    cfpb.mark_templates(rows)
    assert {r["template"] for r in rows} == {"yes"}


def test_edited_copies_are_caught_by_their_opening() -> None:
    edited = [
        LETTER + f" Personal note number {chr(65 + i)} about my situation." for i in range(20)
    ]
    rows = _rows(edited)
    cfpb.mark_templates(rows)
    assert {r["template"] for r in rows} == {"yes"}
    assert rows[0]["template_group"].startswith("o")  # matched on the opening, not full text


def test_short_stories_are_never_matched_on_opening_alone() -> None:
    short = [f"Zelle scam, lost money {chr(65 + i)}{chr(70 + i)}" for i in range(25)]
    rows = _rows(short)
    cfpb.mark_templates(rows)
    assert {r["template"] for r in rows} == {"no"}


def test_summary_reports_trends_with_and_without_templates(tmp_path: Path) -> None:
    rows = [row(str(i), story=LETTER, received="2025-01-10") for i in range(20)]
    rows += [row("100", story="Bank impersonation call", received="2025-02-02")]
    net = FakeArchive({"CCDB_Export_A.zip": make_zip(rows)})
    s = cfpb.load(tmp_path, now=TUESDAY, fetch=net, exports=("CCDB_Export_A.zip",))
    assert (s.template_rows, s.template_groups) == (20, 1)
    assert s.by_month == {"2025-01": 20, "2025-02": 1}
    assert s.by_month_without_templates == {"2025-01": 0, "2025-02": 1}
    saved = json.loads((tmp_path / cfpb.CLEAN_DIR / cfpb.SUMMARY_FILE).read_text(encoding="utf-8"))
    assert saved["templates"]["rows"] == 20
    assert {r["template"] for r in read_clean(tmp_path)} == {"yes", "no"}
