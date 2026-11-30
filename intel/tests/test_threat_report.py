"""The threat report: every figure computed from (fake) clean data, every section present."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from intel import cfpb
from intel import threat_report as tr


def _write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fake_data(data_dir: Path, *, with_cfpb_file: bool = True, with_classifier: bool = True) -> None:
    clean = data_dir / "clean"
    ic3 = []
    for k, name in enumerate(tr.SCAM_TYPES_IC3, start=1):
        for year, scale in (("2023", 1.0), ("2024", 1.5), ("2025", 2.0)):
            ic3.append(
                {
                    "crime_type": name,
                    "kind": "crime_type",
                    "group": "all",
                    "year": year,
                    "measure": "losses_usd",
                    "value": int(k * 100e6 * scale),
                }
            )
        ic3.append(
            {
                "crime_type": name,
                "kind": "crime_type",
                "group": "60+",
                "year": "2025",
                "measure": "losses_usd",
                "value": int(k * 50e6),
            }
        )
    ic3.append(
        {
            "crime_type": "Ransomware",
            "kind": "crime_type",
            "group": "all",
            "year": "2025",
            "measure": "losses_usd",
            "value": 1,
        }
    )  # not a scam type: left out
    _write(clean / "ic3/ic3_crime_types.csv", ic3)
    _write(
        clean / "ic3/ic3_headlines.csv",
        [
            {"figure": f, "value": v, "unit": u}
            for f, v, u in (
                ("complaints_total", 1000000, "count"),
                ("losses_total", "20.0", "usd_billions"),
                ("complaints_60plus", 200000, "count"),
                ("losses_60plus", "8.0", "usd_billions"),
                ("complainants_60plus_lost_over_100k", 12000, "count"),
                ("complaints_crypto", 180000, "count"),
                ("losses_crypto", "11.0", "usd_billions"),
            )
        ],
    )
    _write(
        clean / "ftc/ftc_release_2025.csv",
        [{"figure": "fraud_losses_2025", "value": "16", "unit": "usd_billions"}],
    )
    _write(
        clean / "ftc/ftc_categories_2022_2024.csv",
        [
            {"category": "x", "subcategory": sub, "year": y, "reports": 1000 + i * 100}
            for sub in (
                "Business Imposters",
                "Government Imposters",
                "Romance Scams",
                "Tech Support Scams",
                "Job Scams & Employment Agencies",
            )
            for i, y in enumerate(("2022", "2023", "2024"))
        ],
    )
    _write(
        clean / "fincen/sar_filings_by_year.csv",
        [
            {"year": y, "filings": n}
            for y, n in (("2014", 800000), ("2019", 1100000), ("2024", 2000000))
        ],
    )
    _write(
        clean / "fincen/sar_filings_by_activity.csv",
        [
            {"activity_type": t, "year": y, "filings": n}
            for t in tr.FINCEN_TYPES
            for y, n in (("2019", 100), ("2024", 300))
        ],
    )
    _write(
        clean / "fed/fednow_volume.csv",
        [
            {"period": "2024", "period_type": "annual", "settled_payments": 1000, "value_usd": 10},
            {"period": "2025", "period_type": "annual", "settled_payments": 5000, "value_usd": 50},
            {
                "period": "2026:Q2",
                "period_type": "quarterly",
                "settled_payments": 2000,
                "value_usd": 20,
            },
            {
                "period": "2026:Q3",
                "period_type": "quarterly",
                "settled_payments": 3000,
                "value_usd": 370_000_000_000,
            },
        ],
    )
    _write(
        clean / "fed/rtp_totals.csv",
        [
            {"year": "2024", "settled_payments": 100, "value_usd": 246_000_000_000},
            {"year": "2025", "settled_payments": 150, "value_usd": 1_450_000_000_000},
        ],
    )
    summary = {
        "rows_kept": 300,
        "window": {"from": "2023-09-01", "to": "2026-08-14"},
        "templates": {"rows": 40, "groups": 2},
        "by_month": {"2024-01": 100, "2025-01": 150, "2025-02": 50},
        "by_month_without_templates": {"2024-01": 100, "2025-01": 110, "2025-02": 50},
        "by_product": {"Checking or savings account": 200, "Prepaid card": 100},
    }
    (clean / "cfpb").mkdir(parents=True, exist_ok=True)
    (clean / "cfpb/summary.json").write_text(json.dumps(summary), encoding="utf-8")
    if with_cfpb_file:
        rows = [
            {c: "" for c in cfpb.OUTPUT_COLUMNS}
            | {
                "complaint_id": str(i),
                "company": f"Bank {i % 3}",
                "template": "yes" if i < 4 else "no",
            }
            for i in range(30)
        ]
        cfpb.write_clean(rows, data_dir / cfpb.CLEAN_DIR / cfpb.CLEAN_FILE)
    if with_classifier:
        (data_dir / "reports").mkdir(parents=True, exist_ok=True)
        block = {"n": 38, "accuracy": 0.5263, "range_95": [0.37, 0.68]}
        (data_dir / "reports/classifier_step7.json").write_text(
            json.dumps(
                {
                    "model": {"overall_random_test": block},
                    "rules": {"overall_random_test": block | {"accuracy": 0.4211}},
                }
            ),
            encoding="utf-8",
        )


def test_ic3_growth_is_ordered_and_leaves_out_non_scam_types(tmp_path: Path) -> None:
    fake_data(tmp_path)
    growth = tr.ic3_growth(tr.Data(tmp_path))
    assert growth[0].name == tr.SCAM_TYPES_IC3[-1]  # largest 2025 losses first
    assert "Ransomware" not in {g.name for g in growth}
    assert growth[0].change == pytest.approx(1.0)  # doubled from 2023 to 2025


def test_older_victims_share_of_each_type(tmp_path: Path) -> None:
    fake_data(tmp_path)
    older = tr.ic3_older_victims(tr.Data(tmp_path))
    assert len(older) == 5
    assert older[0][2] == pytest.approx(0.25)  # 50M of 200M per unit


def test_fincen_and_instant_payment_trends(tmp_path: Path) -> None:
    fake_data(tmp_path)
    fin = tr.fincen_trends(tr.Data(tmp_path))
    assert fin["total"].change == pytest.approx(1.5)
    assert all(g.change == pytest.approx(2.0) for g in fin["types"])
    inst = tr.instant_payments(tr.Data(tmp_path))
    assert inst["fednow_payments"].change == pytest.approx(4.0)
    assert inst["fednow_latest_quarter"][0] == "2026:Q3"


def test_cfpb_trends_show_templates_and_companies(tmp_path: Path) -> None:
    fake_data(tmp_path)
    cf = tr.cfpb_trends(tr.Data(tmp_path), tmp_path)
    assert cf["per_year"]["2025"] == (200, 160)
    assert [c for c, _, _ in cf["top_companies"]] == [
        "Bank 1",
        "Bank 2",
        "Bank 0",
    ]  # templates left out
    assert sum(n for _, n, _ in cf["top_companies"]) == 26


def test_cfpb_trends_without_the_clean_story_file(tmp_path: Path) -> None:
    fake_data(tmp_path, with_cfpb_file=False)
    assert tr.cfpb_trends(tr.Data(tmp_path), tmp_path)["top_companies"] == []


def test_classifier_note_with_and_without_results(tmp_path: Path) -> None:
    fake_data(tmp_path)
    assert "53% of the time" in tr.classifier_note(tmp_path)
    assert "docs/classifier_results.md" in tr.classifier_note(tmp_path / "elsewhere")


@pytest.mark.parametrize(
    ("value", "text"), [(2.5e12, "$2.50T"), (8.65e9, "$8.65B"), (363e6, "$363M")]
)
def test_money_formatting(value: float, text: str) -> None:
    assert tr._usd(value) == text


def test_growth_with_a_zero_start() -> None:
    assert tr.Growth("x", 0, None, 5).change == 0.0


def test_rendered_report_has_every_section_and_its_sources(tmp_path: Path) -> None:
    fake_data(tmp_path)
    text = tr.render(tr.build(tmp_path))
    for heading in (
        "## Key findings",
        "## Which scams are growing",
        "## Who is hit hardest",
        "## How the money moves",
        "## What banks report",
        "## What complainants write",
        "## What this means for the lab",
        "## Sources and limits",
    ):
        assert heading in text
    assert "rose 100% from 2023 to 2025" in text  # no doubled "+" sign in sentences
    assert "$1.45T" in text
    assert "does not show wrongdoing" in text
    assert "nothing in this report comes from the simulator" in text
    assert text.count("(160 without templates)") == 1


def test_report_without_companies(tmp_path: Path) -> None:
    fake_data(tmp_path, with_cfpb_file=False)
    assert "Most-named companies" not in tr.render(tr.build(tmp_path))


def test_command_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_data(tmp_path)
    out = tmp_path / "docs" / "report.md"
    monkeypatch.setattr(tr, "REPORT_FILE", out)
    assert tr.main(["--data-dir", str(tmp_path)]) == 0
    assert out.read_text(encoding="utf-8").startswith("# Scam threat report: DRAFT")
    assert "Wrote" in capsys.readouterr().out
