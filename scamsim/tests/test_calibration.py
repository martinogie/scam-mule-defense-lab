"""Calibration targets: complete, consistent with the taxonomy, and recomputable from the data."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import pytest
import yaml

from intel.taxonomy import load_taxonomy
from scamsim import calibration as cal

TARGETS = cal.load_targets()
REFERENCE = Path(__file__).resolve().parents[2] / "intel" / "reference"


# --- The real file -----------------------------------------------------------------------------


def test_every_target_has_a_source_and_a_date() -> None:
    """Phase 1 is done when every calibration target has a source and a date."""
    for t in TARGETS.targets:
        assert t.source, t.id
        assert t.source_date, t.id


def test_the_file_covers_mix_amounts_ages_rails_and_assumptions() -> None:
    groups = {t.group for t in TARGETS.targets}
    assert groups >= {
        "scam_mix_dollars",
        "scam_mix_counts",
        "loss_size",
        "age",
        "rails",
        "population",
    }
    assert "aml" not in groups  # AML belongs to the AML Lab (ADR 0006)
    assert len(TARGETS.of_kind("assumption")) == 34
    assert len(TARGETS.of_kind("ranking")) == 1


def test_every_published_target_can_be_recomputed_and_no_recipe_is_orphaned() -> None:
    published = {t.id for t in TARGETS.of_kind("published")}
    assert published == set(cal.RECIPES)


def test_every_assumption_has_a_one_line_reason_and_a_status() -> None:
    for t in TARGETS.of_kind("assumption"):
        assert t.reason
        assert len(t.reason) <= 200, f"{t.id}: keep the reason to one line"
        assert t.status in cal.STATUSES
        assert t.tolerance is not None
        assert t.tolerance.rule.startswith("range")  # assumptions are tested across a range


def test_bank_impersonation_is_a_ranking_not_a_number() -> None:
    bank = TARGETS.get("ftc_bank_impersonation_largest_business_share")
    assert bank.kind == "ranking"
    assert bank.value is None
    assert "largest share of ~$1bn business impersonation (FTC, June 2026)" in (
        bank.statement or ""
    )


def test_modelled_ic3_types_match_the_taxonomy_and_the_ic3_report() -> None:
    ic3_names = {
        line.strip()
        for line in (REFERENCE / "ic3_2025_crime_types.txt")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip() and not line.startswith("#")
    }
    taxonomy = load_taxonomy()
    for type_id, ic3_name in TARGETS.modelled_ic3_types.items():
        assert type_id in taxonomy.ids
        assert ic3_name in ic3_names
        assert ic3_name in {m.category for m in taxonomy.get(type_id).ic3}
    assert set(cal._MODELLED) == set(TARGETS.modelled_ic3_types.values())  # code and file agree


def test_scam_mix_shares_add_up_to_one() -> None:
    for group in ("scam_mix_dollars", "scam_mix_counts"):
        total = sum(t.value or 0 for t in TARGETS.targets if t.group == group)
        assert total == pytest.approx(1.0, abs=0.002), group


def test_scams_are_a_bigger_share_of_dollars_than_of_complaints_for_investment() -> None:
    """A stylised fact the simulator must reproduce."""
    dollars = TARGETS.get("ic3_loss_share_investment").value or 0
    counts = TARGETS.get("ic3_count_share_investment").value or 0
    assert dollars > counts


# --- Tolerances and within() -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("target_id", "inside", "outside"),
    [
        ("ic3_loss_share_investment", 0.50, 0.60),  # abs 0.05 around 0.5433
        ("ic3_average_loss_investment", 90_000, 160_000),  # rel 0.3 around 118,500
        ("median_reporting_delay_days_job", 20, 40),  # range [7, 30]
    ],
)
def test_within_uses_the_tolerance(target_id: str, inside: float, outside: float) -> None:
    target = TARGETS.get(target_id)
    assert cal.within(target, inside)
    assert not cal.within(target, outside)


def test_within_refuses_a_ranking() -> None:
    with pytest.raises(cal.CalibrationError, match="is a ranking"):
        cal.within(TARGETS.get("ftc_bank_impersonation_largest_business_share"), 1.0)


def test_unknown_target_lookup() -> None:
    with pytest.raises(KeyError, match="no calibration target"):
        TARGETS.get("nonexistent")


# --- Broken files are refused ------------------------------------------------------------------


def _variant(tmp_path: Path, change: Any) -> Path:
    data = yaml.safe_load(cal.TARGETS_FILE.read_text(encoding="utf-8"))
    change(data)
    path = tmp_path / "targets.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def _first(which: str, **updates: Any) -> Any:
    def change(d: dict) -> None:  # type: ignore[type-arg]
        target = next(t for t in d["targets"] if t["kind"] == which)
        for key, value in updates.items():
            if value is None:
                target.pop(key, None)
            else:
                target[key] = value

    return change


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["targets"].append(dict(d["targets"][0])), "duplicate target ids"),
        (_first("published", id="Bad Id"), "lower_snake_case"),
        (_first("published", kind="guess"), "kind must be one of"),
        (_first("published", source=None), "missing 'source'"),
        (_first("published", source_date="March 2025"), "source_date must be a date"),
        (_first("published", value="half"), "value must be a number"),
        (_first("assumption", value=0.99), "outside its own tolerance"),  # range [0.005, 0.03]
        (
            _first("published", tolerance={"abs": 0.1, "rel": 0.1}),
            "exactly one of abs, rel or range",
        ),
        (_first("published", tolerance={"abs": -1}), "must be a positive number"),
        (_first("published", tolerance={"range": [0.6, 0.5]}), "low < high"),
        (_first("published", tolerance={"fuzzy": 1}), "unknown tolerance"),
        (_first("published", derivation=None), "missing 'derivation'"),
        (_first("assumption", reason=None), "missing 'reason'"),
        (_first("assumption", status="maybe"), "status must be one of"),
        (_first("ranking", statement=None), "missing 'statement'"),
        (lambda d: d["targets"].__setitem__(0, "a string"), "must be a mapping"),
        (lambda d: d.pop("modelled_ic3_types"), "modelled_ic3_types must list"),
        (lambda d: d.update(version="one"), "version must be a whole number"),
        (lambda d: d.pop("targets"), "'targets' list"),
    ],
)
def test_broken_files_are_refused(tmp_path: Path, change: Any, message: str) -> None:
    with pytest.raises(cal.CalibrationError, match=message):
        cal.load_targets(_variant(tmp_path, change))


def test_a_month_is_accepted_as_a_source_date(tmp_path: Path) -> None:
    targets = cal.load_targets(_variant(tmp_path, _first("published", source_date="2025-03")))
    assert targets.of_kind("published")[0].source_date == "2025-03"


# --- Recomputing from (fake) clean data --------------------------------------------------------


def _write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fake_clean_data(data_dir: Path) -> None:
    clean = data_dir / "clean"
    ic3 = []
    for k, name in enumerate(cal._MODELLED, start=1):
        for group in ("all", "60+"):
            ic3.append(
                {
                    "crime_type": name,
                    "measure": "losses_usd",
                    "group": group,
                    "year": "2025",
                    "value": k * 1_000_000,
                }
            )
            ic3.append(
                {
                    "crime_type": name,
                    "measure": "complaints",
                    "group": group,
                    "year": "2025",
                    "value": k * 100,
                }
            )
    _write(clean / "ic3/ic3_crime_types.csv", ic3)
    _write(
        clean / "ic3/ic3_headlines.csv",
        [
            {"figure": "losses_total", "value": "20.0", "unit": "usd_billions"},
            {"figure": "losses_60plus", "value": "8.0", "unit": "usd_billions"},
            {"figure": "complaints_total", "value": "1000", "unit": "count"},
            {"figure": "complaints_60plus", "value": "200", "unit": "count"},
            {"figure": "complainants_60plus_lost_over_100k", "value": "12", "unit": "count"},
        ],
    )
    _write(
        clean / "ftc/ftc_top_fraud_categories_2024.csv",
        [
            {"category": c, "median_loss_usd": 1000 + i, "pct_reporting_loss": 20 + i}
            for i, c in enumerate(
                [
                    "Investment Related",
                    "Imposter Scams",
                    "Online Shopping and Negative Reviews",
                    "Business and Job Opportunities",
                ]
            )
        ],
    )
    _write(
        clean / "ftc/ftc_release_2025.csv",
        [
            {"figure": "business_impersonation_losses_2025", "value": "1", "unit": "usd_billions"},
            {
                "figure": "government_impersonation_losses_2025",
                "value": "800",
                "unit": "usd_millions",
            },
        ],
    )
    fed = [
        {
            "payment_type": p,
            "year": "2024",
            "number_billions": n,
            "value_trillions_usd": v,
            "average_usd": a,
        }
        for p, n, v, a in (
            ("Total", 200, 100, 500),
            ("Cards", 150, 10, 66),
            ("Automated clearinghouse (ACH)", 40, 70, 1750),
            ("Checks", 10, 20, 2000),
            ("Credit cards", 60, 6, 100),
            ("Debit cards", 90, 4, 44),
        )
    ]
    _write(clean / "fed/noncash_payments.csv", fed)
    _write(
        clean / "fed/rtp_totals.csv",
        [{"year": "2025", "settled_payments": 1000, "value_usd": 3_000_000}],
    )
    _write(
        clean / "census/metro_areas.csv",
        [
            {
                "cbsa": str(i),
                "name": f"M{i}",
                "kind": "metro" if i < 12 else "micro",
                "population": 100 - i,
                "lat": 0,
                "lon": 0,
            }
            for i in range(14)
        ],
    )
    _write(clean / "census/us_population.csv", [{"date": "2025-07-01", "population": 3000}])
    _write(
        clean / "census/adult_population_by_age.csv",
        [
            {"age_band": band, "people": 1, "share_of_adults": share, "estimate_date": "2025-07-01"}
            for band, share in (
                ("18-29", 0.2),
                ("30-39", 0.17),
                ("40-49", 0.16),
                ("50-59", 0.15),
                ("60-69", 0.15),
                ("70-79", 0.11),
                ("80+", 0.06),
            )
        ],
    )


def _targets_matching(data_dir: Path, tmp_path: Path, nudge: str | None = None) -> cal.Targets:
    """A copy of the real targets file whose published values equal the fake data's."""
    data = cal.CleanData(data_dir)

    def change(d: dict) -> None:  # type: ignore[type-arg]
        for t in d["targets"]:
            if t["kind"] == "published":
                t["value"] = round(cal.RECIPES[t["id"]](data), 6) * (1.5 if t["id"] == nudge else 1)

    return cal.load_targets(_variant(tmp_path, change))


def test_recompute_matches_and_catches_a_mistyped_value(tmp_path: Path) -> None:
    fake_clean_data(tmp_path / "data")
    good = cal.recompute(tmp_path / "data", _targets_matching(tmp_path / "data", tmp_path))
    assert all(c.matches for c in good)
    assert len(good) == len(cal.RECIPES)
    bad = cal.recompute(
        tmp_path / "data", _targets_matching(tmp_path / "data", tmp_path, nudge="frps_average_ach")
    )
    assert [c.id for c in bad if not c.matches] == ["frps_average_ach"]


def test_recompute_knows_every_fake_figure(tmp_path: Path) -> None:
    fake_clean_data(tmp_path / "data")
    data = cal.CleanData(tmp_path / "data")
    assert cal.RECIPES["ic3_60plus_share_of_losses"](data) == pytest.approx(0.4)
    assert cal.RECIPES["rtp_average_payment"](data) == pytest.approx(3000)
    with pytest.raises(KeyError, match="not in the clean data"):
        data.ic3("Ransomware", "losses_usd")


def test_recompute_refuses_a_published_target_without_a_recipe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_clean_data(tmp_path / "data")
    monkeypatch.delitem(cal.RECIPES, "frps_average_ach")
    with pytest.raises(cal.CalibrationError, match="no recipe"):
        cal.recompute(tmp_path / "data")


def test_command_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cal.main([]) == 0
    assert "82 targets OK" in capsys.readouterr().out
    fake_clean_data(tmp_path / "data")
    matching = _targets_matching(tmp_path / "data", tmp_path)
    off = _targets_matching(tmp_path / "data", tmp_path, nudge="frps_average_check")
    monkeypatch.setattr(cal, "load_targets", lambda: matching)
    assert cal.main(["--check-data", "--data-dir", str(tmp_path / "data")]) == 0
    assert "47 of 47 published targets match" in capsys.readouterr().out
    monkeypatch.setattr(cal, "load_targets", lambda: off)
    assert cal.main(["--check-data", "--data-dir", str(tmp_path / "data")]) == 1
    assert "MISMATCH frps_average_check" in capsys.readouterr().out


# --- Martins' decisions (29 Nov 2026) ----------------------------------------------------------


def test_every_assumption_is_approved() -> None:
    """Martins approved the first 18 on 29-30 Nov 2026, the three population ones on 30 Nov and the
    three step 6 ones (stolen cards, account takeover, wrong disputes) on 1 Dec."""
    status = {t.id: t.status for t in TARGETS.of_kind("assumption")}
    # The ten session-signal assumptions (Phase 3 step 1) await Martins' approval (2 Dec 2026).
    assert {k for k, v in status.items() if v == "proposed"} == {
        k for k in status if k.startswith("session_")
    }
    assert {v for k, v in status.items() if not k.startswith("session_")} == {"approved"}
    assert "share_reported_after_30_days" not in {t.id for t in TARGETS.targets}  # dropped


def test_young_mule_accounts_use_the_12_month_definition() -> None:
    target = TARGETS.get("mule_young_account_share")
    assert cal.YOUNG_ACCOUNT_MONTHS == 12
    assert f"{cal.YOUNG_ACCOUNT_MONTHS} months" in target.description
    assert (target.value or 0) > 0.5  # the stylised fact: MOST mule accounts are young
    assert target.tolerance is not None
    assert target.tolerance.low >= 0.4
    assert cal.is_young_account(11.9)
    assert not cal.is_young_account(12)


def test_reporting_delay_has_a_median_for_every_type_that_gets_reported() -> None:
    taxonomy = load_taxonomy()
    expected = {f"median_reporting_delay_days_{i}" for i in taxonomy.ids if i != "not_a_scam"}
    found = {t.id for t in TARGETS.targets if t.id.startswith("median_reporting_delay_days_")}
    assert found == expected
    assert "median_reporting_delay_days" not in {t.id for t in TARGETS.targets}  # replaced


def test_long_cons_send_a_meaningful_share_of_labels_past_the_60_day_window() -> None:
    spread = TARGETS.get("reporting_delay_spread").value or 0
    late = {
        type_id: cal.share_reported_after(
            60, TARGETS.get(f"median_reporting_delay_days_{type_id}").value or 0, spread
        )
        for type_id in ("romance", "investment", "impersonation_bank")
    }
    assert late["romance"] > 0.3
    assert late["investment"] > 0.3
    assert late["impersonation_bank"] < 0.01  # fast scams mature quickly


def test_share_reported_after() -> None:
    assert cal.share_reported_after(60, 60, 1.0) == pytest.approx(0.5)
    assert cal.share_reported_after(60, 45, 1.0) == pytest.approx(0.387, abs=0.001)
    assert cal.share_reported_after(1, 60, 1.0) > 0.99
