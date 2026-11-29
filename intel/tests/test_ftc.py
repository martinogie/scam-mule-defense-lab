"""FTC loader: Data Book 2024 tables (text and by position) and the June 2026 release. Offline."""

from __future__ import annotations

import csv
import functools
import io
from datetime import datetime
from pathlib import Path

import pdfplumber
import pytest

from intel import ftc
from intel.download import register_by_hand
from intel.tests.pdf_helpers import Op, make_pdf, text_lines
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)
LICENCE = "US government work"

CATEGORIES = [
    "Advance Payments for Credit Services",
    "Auto Related",
    "Banks and Lenders",
    "Business and Job Opportunities",
    "Charitable Solicitations",
    "Computer Equipment and Software",
    "Credit Cards",
    "Debt Collection",
    "Education",
    "Funeral Services",
    "Grants",
    "Health Care",
    "Home Improvement, Repair, and Solar",
    "Identity Theft",
    "Imposter Scams",
    "Internet Services",
    "Investment Related",
    "Magazines and Books",
    "Miscellaneous Reports",
    "Office Supplies and Services",
    "Online Shopping and Negative Reviews",
    "Prizes, Sweepstakes and Lotteries",
    "Tax Preparers",
    "Telephone and Mobile Services",
    "Television and Electronic Media",
    "Unspecified Reports",
]

# B3 groups: (category, subcategories). The real Data Book's awkward cases are all here.
B3_GROUPS = [
    ("Health Care", ["Diet Products, Plans & Centers", "Health Care Billing*", "Misc. Medical*"]),
    # Long name: wrapped over two lines, the second line sits between rows (centred label).
    ("Home Improvement, Repair, and Solar", ["Home Furnishings", "Home Warranties", "Housing"]),
    # Long name wrapped onto three lines of the category column (two rows give it room).
    ("Computer Equipment and Software", ["Computer Equipment & Software", "Software Support"]),
    (
        "Imposter Scams",
        [
            "Business Imposters",
            "Family & Friend Imposters",
            "Government Imposters",
            "Romance Scams",
            "Tech Support Scams",
        ],
    ),
    # Glued to its category in the layout, and wrapped in footnote marks.
    ("Credit Cards", ["§Credit Cards§"]),
] + [
    (c, [f"Item {k}" for k in range(1, 4)])
    for c in CATEGORIES
    if c
    not in {
        "Health Care",
        "Home Improvement, Repair, and Solar",
        "Computer Equipment and Software",
        "Imposter Scams",
        "Credit Cards",
    }
]

FOOTER = "FEDERAL TRADE COMMISSION ftc.gov/data"
CAT_X, SUB_X, ROW = 50.0, 134.0, 22.0
NUM_X = (322, 368, 408, 455, 494, 541)


@functools.cache
def _width(text: str) -> float:
    """Width of a word in the test PDF's font, measured by drawing it."""
    with pdfplumber.open(io.BytesIO(make_pdf([[("text", 0, 100, text)]]))) as pdf:
        return float(pdf.pages[0].extract_words()[-1]["x1"])


def _wrap(name: str, width: float = SUB_X - CAT_X - 6) -> list[str]:
    """Split a category name over lines that fit the category column, like the real report."""
    lines: list[str] = []
    for word in name.split(" "):
        if lines and _width(f"{lines[-1]} {word}") <= width:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines


def b3_pages() -> list[list[Op]]:
    """Two Appendix B3 pages laid out like the real one (category | subcategory | 6 numbers)."""
    pages: list[list[Op]] = []
    groups = list(B3_GROUPS)
    while groups:
        ops: list[Op] = [
            ("text", 49, 40, "Appendix B3: Detailed Report Categories over Three Years"),
            ("text", CAT_X, 100, "Category"),
            ("text", 83, 100, "Alias"),
            ("text", SUB_X, 100, "Subcategory"),
        ]
        ops.extend(("text", x - 6, 112, "Reports") for x in NUM_X)
        top = 140.0
        ops.append(("rule", 45, top - 4, 560))
        while groups and top < 640:
            category, subs = groups.pop(0)
            group_top = top
            for sub in subs:
                ops.append(("text", SUB_X, top, sub))
                ops += [
                    ("text", x, top, v)
                    for x, v in zip(
                        NUM_X, ("1,234", "0.10%", "2,345", "0.20%", "3,456", "0.30%"), strict=True
                    )
                ]
                top += ROW
            if category == "Home Improvement, Repair, and Solar":
                # Centred label: its second line sits between two rows that carry numbers.
                ops.append(("text", CAT_X, group_top, "Home Improvement,"))
                ops.append(("text", CAT_X, group_top + 9, "Repair, and Solar†"))
            elif category == "Credit Cards":
                # Glued: the category ends right against the subcategory, as "Software" met
                # "Computer" in the real report, so a whole-page read joins them into one word.
                ops.append(
                    ("text", SUB_X - 2.5 - _width("Credit Cards"), group_top, "Credit Cards")
                )
            else:
                for k, line in enumerate(_wrap(category)):
                    ops.append(("text", CAT_X, group_top + 9 * k, line))
            ops.append(("rule", 45, top - 4, 560))
        ops.append(("text", 50, 700, "Reports about credit report users were merged in 2024."))
        ops.append(("text", 300, 760, f"{FOOTER} {86 + len(pages)}"))
        pages.append(ops)
    return pages


def data_book_pdf(b3: list[list[Op]] | None = None) -> bytes:
    contents = text_lines(
        [
            "Table of Contents",
            "Identity Theft Reports by Type 14",
            "Top 10 Fraud Categories 8",
            f"{FOOTER} 1",
        ]
    )
    top10 = text_lines(
        [
            "Top 10 Fraud Categories",
            "% Reporting $ Median $",
            "Rank Category # of Reports Total $ Loss",
        ]
        + [
            f"{k} {c} {k * 1000:,} {20 + k}% ${k * 100:,}M ${k * 50:,}"
            for k, c in enumerate(CATEGORIES[:10], 1)
        ]
        + ["Identity Theft Types", f"{FOOTER} 8"]
    )
    theft = text_lines(
        [
            "Identity Theft Reports by Type",
            "Theft Type Theft Subtype # of Reports",
            "Bank Account Debit Cards, Electronic Funds Transfer, or ACH 42,041 +0%",
            "Existing Accounts 17,645 -6%",
            "Credit Card New Accounts 406,110 +7%",
            "Existing Accounts 52,428 +17%",
            "Employment or Tax-Related Tax Fraud 54,725 -10%",
            "Government Documents or Driver's License Issued\\Forged 9,501 +6%",
            "Benefits",
            "Loan or Lease Auto Loan\\Lease 60,188 +16%",
            "Other Identity Theft Insurance 15,587 +37%",
            "Phone or Utilities Utilities - New Accounts 27,653 -4%",
            f"{FOOTER} 14",
        ]
    )
    b2 = text_lines(
        [
            "Appendix B2: Report Categories over Three Years",
            "Category # of Reports % # of Reports %",
        ]
        + [
            f"{c} {k * 10:,} 0.{k:02d}% {k * 11:,} 0.{k:02d}% {k * 12:,} 0.{k:02d}%"
            for k, c in enumerate(CATEGORIES, 1)
        ]
        + [f"{FOOTER} 85"]
    )
    return make_pdf([contents, top10, theft, b2, *(b3 if b3 is not None else b3_pages())])


RELEASE_HTML = """<html><head>
<meta property="article:published_time" content="2026-06-15T14:01:01-04:00" />
</head><body>
<p>window.a2a_config={}; FTC Data Show People Reported Losing $3.5 Billion</p>
<p>New data reveal that people reported losing a staggering $3.5 billion to imposter scams in 2025,
with reported losses increasing nearly three times since 2020.</p>
<p>Last year, people reported losing nearly $1 billion to business impersonators
with the highest reported
losses to bank impersonators&mdash;and about $920 million to government impersonators,
up from $866 million
and $789 million respectively in 2024.</p>
<p>The FTC has seen an increase: about $16 billion was reported lost in 2025,
the highest on record.</p>
</body></html>"""


@pytest.fixture
def book(tmp_path: Path) -> Path:
    path = tmp_path / "book.pdf"
    path.write_bytes(data_book_pdf())
    return path


def test_pages_get_their_printed_numbers(book: Path) -> None:
    numbers = [n for n, _ in ftc.pages_with_numbers(book)]
    assert numbers[:5] == [1, 8, 14, 85, 86]


def test_top_ten_skips_the_contents_page(book: Path) -> None:
    rows = ftc.top_fraud_categories(ftc.pages_with_numbers(book))
    assert len(rows) == 10
    assert rows[0] == {
        "rank": "1",
        "category": CATEGORIES[0],
        "reports": "1000",
        "pct_reporting_loss": "21",
        "total_loss_usd_millions": "100",
        "median_loss_usd": "50",
        "year": "2024",
        "page": "8",
    }


def test_identity_theft_types_and_wrapped_type_names(book: Path) -> None:
    rows = ftc.identity_theft_types(ftc.pages_with_numbers(book))
    assert {r["theft_type"] for r in rows} == {
        "Bank Account",
        "Credit Card",
        "Employment or Tax-Related",
        "Government Documents or Benefits",
        "Loan or Lease",
        "Other Identity Theft",
        "Phone or Utilities",
    }
    existing = [
        r
        for r in rows
        if r["theft_type"] == "Credit Card" and r["theft_subtype"] == "Existing Accounts"
    ]
    assert existing[0]["reports"] == "52428"
    assert existing[0]["page"] == "14"


def test_b3_read_by_position_handles_the_awkward_layouts(book: Path) -> None:
    rows = ftc.b3_rows(book, set(CATEGORIES))
    pairs = {(c, s) for c, s, _, _ in rows}
    assert ("Health Care", "Health Care Billing") in pairs  # not ("Health Care", "Billing")
    assert ("Home Improvement, Repair, and Solar", "Home Furnishings") in pairs  # centred label
    assert (
        "Computer Equipment and Software",
        "Computer Equipment & Software",
    ) in pairs  # wrapped category name
    assert ("Credit Cards", "Credit Cards") in pairs  # glued word split, footnote marks removed
    assert sum(c == "Imposter Scams" for c, _, _, _ in rows) == 5
    assert len(rows) == sum(len(subs) for _, subs in B3_GROUPS)
    assert {p for _, _, _, p in rows} == {86, 87, 88, 89}  # several pages, printed numbers
    assert rows[0][2] == ["1,234", "0.10%", "2,345", "0.20%", "3,456", "0.30%"]


def test_b3_category_not_in_b2_is_refused(book: Path) -> None:
    with pytest.raises(ftc.SourceFormatError, match="is not in Appendix B2"):
        ftc.b3_rows(book, set(CATEGORIES) - {"Health Care"})


def test_b3_page_starting_without_a_category_is_refused(tmp_path: Path) -> None:
    pages = b3_pages()
    pages[0] = [
        op for op in pages[0] if not (op[0] == "text" and op[1] == CAT_X and op[3] == "Health Care")
    ]
    path = tmp_path / "book.pdf"
    path.write_bytes(data_book_pdf(pages))
    with pytest.raises(ftc.SourceFormatError, match="row before any category"):
        ftc.b3_rows(path, set(CATEGORIES))


def test_categories_combine_b2_and_b3(book: Path) -> None:
    rows = ftc.categories(ftc.pages_with_numbers(book), book)
    b2 = [r for r in rows if r["table"] == "B2"]
    assert len({r["category"] for r in b2}) == len(CATEGORIES)
    imposter = [r for r in rows if r["subcategory"] == "Romance Scams"]
    assert {r["year"] for r in imposter} == {"2022", "2023", "2024"}
    assert imposter[-1]["reports"] == "3456"
    assert imposter[-1]["pct_of_reports"] == "0.30"


def test_too_few_categories_or_subcategories_are_refused(tmp_path: Path, book: Path) -> None:
    pages = ftc.pages_with_numbers(book)
    short_b2 = [(n, lines[:5]) if n == 85 else (n, lines) for n, lines in pages]
    with pytest.raises(ftc.SourceFormatError, match="categories read from Appendix B2"):
        ftc.categories(short_b2, book)
    few = [g for g in b3_pages()[:1]]
    path = tmp_path / "few.pdf"
    path.write_bytes(data_book_pdf([few[0][:40]]))
    with pytest.raises(ftc.SourceFormatError, match="subcategories read from Appendix B3"):
        ftc.categories(ftc.pages_with_numbers(path), path)


def test_missing_tables_are_reported(book: Path) -> None:
    pages = ftc.pages_with_numbers(book)
    with pytest.raises(ftc.SourceFormatError, match="no page starts a line"):
        ftc.top_fraud_categories([(n, lines) for n, lines in pages if n != 8])
    cut = [(n, lines[:6]) if n == 8 else (n, lines) for n, lines in pages]
    with pytest.raises(ftc.SourceFormatError, match="of the Top 10"):
        ftc.top_fraud_categories(cut)
    cut = [(n, lines[:4]) if n == 14 else (n, lines) for n, lines in pages]
    with pytest.raises(ftc.SourceFormatError, match="identity theft types not read"):
        ftc.identity_theft_types(cut)


def test_release_figures_keep_qualifiers_and_record_bank_as_a_statement() -> None:
    rows = {r["figure"]: r for r in ftc.release_figures(RELEASE_HTML)}
    assert (rows["imposter_losses_2025"]["value"], rows["imposter_losses_2025"]["unit"]) == (
        "3.5",
        "usd_billions",
    )
    assert rows["business_impersonation_losses_2025"]["qualifier"] == "nearly"
    assert rows["government_impersonation_losses_2025"]["qualifier"] == "about"
    assert rows["business_impersonation_losses_2024"]["value"] == "866"
    assert rows["government_impersonation_losses_2024"]["value"] == "789"
    assert rows["fraud_losses_2025"]["value"] == "16"
    bank = rows["bank_impersonation_2025"]
    assert bank["unit"] == "qualitative"
    assert "largest share of ~$1bn business impersonation (FTC, June 2026)" in bank["description"]
    assert "bank impersonators" in bank["quote"]
    assert all(r["published"] == "2026-06-15" for r in rows.values())


@pytest.mark.parametrize(
    ("remove", "message"),
    [
        ("about $16 billion was reported lost in 2025", "fraud_losses_2025 not found"),
        (
            "with the highest reported\nlosses to bank impersonators",
            "bank impersonation statement not found",
        ),
    ],
)
def test_release_without_a_figure_is_refused(remove: str, message: str) -> None:
    with pytest.raises(ftc.SourceFormatError, match=message):
        ftc.release_figures(RELEASE_HTML.replace(remove, ""))


def test_official_names_and_reference_file(book: Path, tmp_path: Path) -> None:
    pages = ftc.pages_with_numbers(book)
    names = ftc.official_names(ftc.categories(pages, book), ftc.identity_theft_types(pages))
    assert "Imposter Scams | Romance Scams" in names
    assert "Identity Theft | Credit Card" in names
    assert "Investment Related" in names
    reference = tmp_path / "names.txt"
    ftc.write_reference(names, reference)
    lines = reference.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("#")
    assert [line for line in lines if not line.startswith("#")] == names


def _register(data: Path, tmp_path: Path) -> None:
    for name, body in ((ftc.DATA_BOOK, data_book_pdf()), (ftc.RELEASE, RELEASE_HTML.encode())):
        saved = tmp_path / name
        saved.write_bytes(body)
        register_by_hand("ftc", saved, "https://www.ftc.gov/x", LICENCE, data_dir=data, now=TUESDAY)


def test_load_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = tmp_path / "data"
    _register(data, tmp_path)
    reference = tmp_path / "reference.txt"
    monkeypatch.setattr(ftc, "REFERENCE_FILE", reference)
    summary = ftc.load(data, update_reference=True)
    assert summary["rows"] == {
        "top10": 10,
        "categories": 3 * (len(CATEGORIES) + sum(len(s) for _, s in B3_GROUPS)),
        "identity_theft": 9,
        "release": 7,
    }
    out = data / ftc.CLEAN_DIR
    assert len(list(csv.DictReader((out / "ftc_release_2025.csv").open(encoding="utf-8")))) == 7
    assert reference.exists()


def test_missing_hand_file_and_command_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = tmp_path / "data"
    with pytest.raises(FileNotFoundError, match=r"intel\.by_hand"):
        ftc.latest_hand_file(data, ftc.DATA_BOOK)
    assert ftc.main(["--data-dir", str(data)], now=MONDAY_MORNING) == 0
    assert "FTC extraction not started" in capsys.readouterr().out
    assert ftc.main(["--data-dir", str(data)], now=TUESDAY) == 1  # files not registered yet
    assert "intel.by_hand" in capsys.readouterr().out
    _register(data, tmp_path)
    assert ftc.main(["--data-dir", str(data)], now=TUESDAY) == 0
    assert "FTC:" in capsys.readouterr().out
