"""IC3 loader: tables and headlines read by heading, with page numbers. Runs offline."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from intel import ic3
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)

NAMES = [
    "Advanced Fee", "BEC", "Botnet", "Confidence/Romance", "Credit Card/Check Fraud", "Data Breach",
    "Employment", "Extortion", "Government Impersonation", "Harassment/Stalking", "Identity Theft",
    "Investment", "Lottery/Sweepstakes/Inheritance", "Malware", "Non-Payment/Non-Delivery", "Other",
    "Overpayment", "Personal Data Breach", "Phishing/Spoofing", "Ransomware", "Real Estate",
    "SIM Swap", "Tech/Customer Support",
]  # fmt: skip


def table(heading: str, money: bool, names: list[str] = NAMES) -> str:
    sign = "$" if money else ""
    lines = ["IC3 Complaints in 2025", heading, "Crime Type 2025 2024 2023"]
    lines += [
        f"{n} {sign}{(i + 1) * 1000:,} {sign}{(i + 1) * 900:,} {sign}{(i + 1) * 800:,}"
        for i, n in enumerate(names)
    ]
    lines += ["Charity 662 * *" if not money else "Charity $7,907,609 * *"]
    lines += ["* Crime Type or Descriptor was not captured in these years."]
    return "\n".join(lines)


def fake_pages() -> list[str]:
    elder_names = [("Business Email Compromise" if n == "BEC" else n) for n in NAMES]
    elder_money = [
        ("Confidence Fraud/Romance" if n == "Confidence/Romance" else n) for n in elder_names
    ]
    return [
        "CONTENTS IC3 Elder Fraud .... 44 Complaints Involving Cryptocurrency .... 52",  # p1
        "Accessibility description: 2025 complaint highlights: 1,008,597 complaints; $20.877 "
        "billion in losses; 26% increase in losses from 2024; $20,699 Average Loss.",  # p2
        table("Three Year Complaint Count Comparison", money=False),  # p3
        table("Three Year Complaint Loss Comparison", money=True),  # p4
        "Crime Types by Age Group IC3 Elder Fraud mention without figures",  # p5 (decoy)
        "IC3 Elder Fraud Complaints filed by Individuals 60+ 201,266 Complaints 37% FROM 2024 "
        "$7.748 Billion in Losses $38,500 Average Loss 12,444 Complainants Lost > $100K",  # p6
        table("60+ Complaint Count", money=False, names=[*elder_names, "Cryptocurrency"]),  # p7
        table("60+ Complaint Losses", money=True, names=[*elder_money, "AI Related"]),  # p8
        "Complaints Involving Cryptocurrency - 2025 181,565 Complaints "
        "$11.366 Billion in Losses",  # p9
    ]


def test_parse_table_reads_names_numbers_and_gaps() -> None:
    rows = ic3.parse_table(
        "Crime Type 2025 2024 2023\nInvestment $8,648 $6,570 $4,570\nCharity 662 * *\nnoise"
    )
    assert rows == [("Investment", (8648, 6570, 4570)), ("Charity", (662, None, None))]


def test_crime_type_rows_by_group_year_and_measure() -> None:
    rows = ic3.crime_type_rows(fake_pages())
    inv = [r for r in rows if r["crime_type"] == "Investment" and r["group"] == "all"]
    assert {(r["year"], r["measure"], r["page"]) for r in inv} == {
        ("2025", "complaints", "3"), ("2024", "complaints", "3"), ("2023", "complaints", "3"),
        ("2025", "losses_usd", "4"), ("2024", "losses_usd", "4"), ("2023", "losses_usd", "4"),
    }  # fmt: skip
    charity = [r for r in rows if r["crime_type"] == "Charity" and r["group"] == "all"]
    assert {r["year"] for r in charity} == {"2025"}  # '*' years are skipped, not zero
    elder_bec = next(r for r in rows if r["printed_as"] == "Business Email Compromise")
    assert (elder_bec["crime_type"], elder_bec["group"]) == ("BEC", "60+")
    romance = next(r for r in rows if r["printed_as"] == "Confidence Fraud/Romance")
    assert romance["crime_type"] == "Confidence/Romance"
    crypto = next(r for r in rows if r["printed_as"] == "Cryptocurrency")
    assert crypto["kind"] == "descriptor"


def test_headlines_skip_pages_that_only_mention_the_heading() -> None:
    rows = {h["figure"]: h for h in ic3.headline_rows(fake_pages())}
    assert rows["complaints_total"]["value"] == "1008597"
    assert rows["losses_total"]["value"] == "20.877"
    assert rows["complaints_60plus"]["page"] == "6"  # not the contents page or the decoy
    assert rows["complainants_60plus_lost_over_100k"]["value"] == "12444"
    assert rows["losses_crypto"]["page"] == "9"
    assert "181,565 Complaints" in rows["complaints_crypto"]["quote"]


def test_missing_table_or_figure_is_reported() -> None:
    pages = fake_pages()
    with pytest.raises(ic3.ReportFormatError, match="no page contains"):
        ic3.crime_type_rows([p for p in pages if "Loss Comparison" not in p])
    broken = [table("Three Year Complaint Count Comparison", False, NAMES[:2]), *pages[3:]]
    with pytest.raises(ic3.ReportFormatError, match="only 3 rows"):
        ic3.crime_type_rows(broken)
    with pytest.raises(ic3.ReportFormatError, match="complaints_total not found"):
        ic3.headline_rows([p for p in pages if "complaint highlights" not in p])


def test_checks_compare_crime_types_with_the_headline() -> None:
    pages = fake_pages()
    result = ic3.checks(ic3.crime_type_rows(pages), ic3.headline_rows(pages))
    assert result["crime_types_2025"] == len(NAMES) + 1  # plus Charity
    assert result["headline_losses_2025_usd"] == 20_877_000_000


def _tiny_pdf(lines: list[str]) -> bytes:
    """A minimal one-page PDF with text, so the real pdfplumber path is tested offline."""
    text = "BT /F1 12 Tf 50 750 Td 14 TL " + " ".join(f"({line}) Tj T*" for line in lines) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(text)} >>\nstream\n{text}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = "%PDF-1.4\n", []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode("latin-1")


def test_page_texts_reads_a_real_pdf(tmp_path: Path) -> None:
    pdf = tmp_path / "tiny.pdf"
    pdf.write_bytes(
        _tiny_pdf(["Three Year Complaint Count Comparison", "Investment 72,984 47,919 39,570"])
    )
    pages = ic3.page_texts(pdf)
    assert len(pages) == 1
    assert ic3.parse_table(pages[0]) == [("Investment", (72984, 47919, 39570))]


def _fetch(url: str) -> Iterator[bytes]:
    yield b"%PDF-1.4 stand-in"


def test_load_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ic3, "page_texts", lambda path: fake_pages())
    summary = ic3.load(tmp_path, now=TUESDAY, fetch=_fetch)
    out = tmp_path / ic3.CLEAN_DIR
    rows = list(csv.DictReader((out / "ic3_crime_types.csv").open(encoding="utf-8")))
    assert len(rows) == summary["crime_type_rows"]
    headlines = list(csv.DictReader((out / "ic3_headlines.csv").open(encoding="utf-8")))
    assert {h["figure"] for h in headlines} == {h.figure for h in ic3.HEADLINES}
    saved = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert saved["source"]["url"] == ic3.URL
    assert saved["pages"] == len(fake_pages())


def test_command_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert ic3.main(["--data-dir", str(tmp_path)], now=MONDAY_MORNING) == 0
    assert "IC3 loader not started" in capsys.readouterr().out
    monkeypatch.setattr(ic3, "page_texts", lambda path: fake_pages())
    assert ic3.main(["--data-dir", str(tmp_path)], now=TUESDAY, fetch=_fetch) == 0
    assert "crime-type figures" in capsys.readouterr().out
