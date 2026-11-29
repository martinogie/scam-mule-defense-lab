"""The scam-type list must be complete, consistent, and include Martins' required types."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from intel.taxonomy import TAXONOMY_FILE, TaxonomyError, load_taxonomy

TAX = load_taxonomy()

# The types Martins approved for Phase 1 (27 Nov 2026). Removing one must be a deliberate change.
REQUIRED = {
    "investment",
    "romance",
    "impersonation_government",
    "impersonation_bank",
    "impersonation_business",
    "purchase_non_delivery",
    "job",
    "tech_support",
    "invoice_redirection_bec",
    "other_scam",
    "unauthorised_fraud",
    "not_a_scam",
}


def test_the_real_file_loads_with_every_required_type() -> None:
    assert set(TAX.ids) == REQUIRED
    assert TAX.version == 1


def test_every_type_maps_to_ftc_and_ic3() -> None:
    for t in TAX.types:
        assert t.ftc, f"{t.id} has no FTC mapping"
        assert t.ic3, f"{t.id} has no IC3 mapping"


def test_unauthorised_fraud_is_the_contrast_case_not_a_scam() -> None:
    assert TAX.get("unauthorised_fraud").authorised_payment is False
    assert TAX.get("not_a_scam").authorised_payment is False
    scams = [t for t in TAX.types if t.id not in {"unauthorised_fraud", "not_a_scam"}]
    assert all(t.authorised_payment for t in scams)


def test_business_email_compromise_feeds_the_simulator() -> None:
    bec = TAX.get("invoice_redirection_bec")
    assert bec.in_simulator
    assert any(m.category == "BEC" and m.match == "exact" for m in bec.ic3)


def test_partial_matches_explain_themselves() -> None:
    """Where no report has a clean match, a note must say how its share is found instead."""
    for t in TAX.types:
        exact = any(m.match == "exact" for m in (*t.ftc, *t.ic3))
        if not exact:
            assert t.note, f"{t.id} has only partial or no matches but no note"


def test_regulation_e_rule_comes_first_with_an_example_of_each_side() -> None:
    """Who sent the money decides unauthorised fraud (refundable) versus a scam (not)."""
    first = TAX.tie_breaks[0]
    assert "Regulation E" in first.rule
    assert "one-time code" in first.rule
    labels = [ex.label for ex in first.examples]
    assert labels == ["unauthorised_fraud", "impersonation_bank"]


def test_pig_butchering_counts_as_investment() -> None:
    lie_rule = next(tb for tb in TAX.tie_breaks if "lie that got the money" in tb.rule)
    pig = next(ex for ex in lie_rule.examples if "Pig butchering" in ex.story)
    assert pig.label == "investment"
    assert "pig butchering" in TAX.get("investment").definition.lower()
    assert "investment" not in TAX.get("romance").definition.split("If the money")[0]


def test_every_worked_example_uses_a_real_type() -> None:
    for tb in TAX.tie_breaks:
        for ex in tb.examples:
            assert ex.label in TAX.ids


def test_mule_recruitment_is_a_yes_no_flag_not_a_type() -> None:
    flag = TAX.flag("mule_recruitment")
    assert flag.values == ("yes", "no")
    assert "mule_recruitment" not in TAX.ids
    with pytest.raises(KeyError, match="unknown flag"):
        TAX.flag("crypto")


def test_unknown_type_lookup_names_the_choices() -> None:
    with pytest.raises(KeyError, match="known: investment"):
        TAX.get("crypto")


def test_mappings_record_subcategories() -> None:
    romance = TAX.get("romance").ftc[0]
    assert (romance.category, romance.subcategory, romance.match) == (
        "Imposter Scams",
        "Romance Scams",
        "exact",
    )


# --- The loader refuses broken files ---------------------------------------------------------


def _write_variant(tmp_path: Path, change: object) -> Path:
    data = yaml.safe_load(TAXONOMY_FILE.read_text(encoding="utf-8"))
    change(data)  # type: ignore[operator]
    path = tmp_path / "taxonomy.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def _set(key: str, value: object, index: int = 0) -> object:
    def change(data: dict) -> None:  # type: ignore[type-arg]
        data["types"][index][key] = value

    return change


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["types"].append(dict(d["types"][0])), "duplicate scam type ids: investment"),
        (_set("id", "Investment Scam"), "lower_snake_case"),
        (_set("definition", "  "), "definition is empty"),
        (_set("ftc", []), "needs at least one FTC mapping"),
        (_set("ic3", [{"crime_type": "Investment", "match": "close"}]), "match must be one of"),
        (_set("ic3", [{"crime_type": "none", "match": "exact"}]), "exactly when match is 'none'"),
        (_set("ftc", [{"match": "exact"}]), "FTC mapping has no category"),
        (_set("ftc", ["Investment Related"]), "each FTC mapping must be a mapping"),
        (_set("authorised_payment", "yes"), "'authorised_payment' must be bool"),
        (lambda d: d.pop("tie_breaks"), "missing 'tie_breaks'"),
        (lambda d: d.update(tie_breaks=[]), "tie_breaks must be a non-empty list"),
        (lambda d: d.update(tie_breaks=["a plain string"]), "must be a mapping with a 'rule'"),
        (lambda d: d["tie_breaks"][0].update(rule=" "), "rule is empty"),
        (
            lambda d: d["tie_breaks"][0]["examples"][0].update(label="crypto"),
            "is not a scam type id",
        ),
        (lambda d: d["tie_breaks"][0]["examples"][0].update(why=""), "needs a story and a reason"),
        (
            lambda d: d["tie_breaks"][0]["examples"].append("story"),
            "each example must be a mapping",
        ),
        (lambda d: d.pop("flags"), "missing 'flags'"),
        (lambda d: d["flags"][0].update(values=[True, False]), "values must be exactly"),
        (lambda d: d["flags"][0].update(id="investment"), "can't share its id"),
        (lambda d: d["flags"][0].update(id="Mule"), "id must be lower_snake_case"),
        (lambda d: d["flags"][0].update(question=""), "needs a question and a definition"),
        (lambda d: d["flags"].append("mule"), "flag #2 must be a mapping"),
        (lambda d: d.update(version=True), "'version' must be int"),
        (lambda d: d["types"].__setitem__(0, "investment"), "type #1 must be a mapping"),
        (
            lambda d: [t.update(authorised_payment=True) for t in d["types"]],
            "unauthorised (non-scam) contrast case",
        ),
    ],
)
def test_broken_files_are_refused(tmp_path: Path, change: object, message: str) -> None:
    with pytest.raises(TaxonomyError, match=message.replace("(", r"\(").replace(")", r"\)")):
        load_taxonomy(_write_variant(tmp_path, change))


def test_a_file_that_is_not_a_mapping_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "taxonomy.yaml"
    path.write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(TaxonomyError, match="must be a YAML mapping"):
        load_taxonomy(path)


# --- Checked against the 2025 reports ---------------------------------------------------------

REFERENCE = Path(__file__).resolve().parents[1] / "reference"


def _names(file: str) -> set[str]:
    lines = (REFERENCE / file).read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.startswith("#")}


def test_every_ic3_name_is_in_the_2025_report_and_cites_its_pages() -> None:
    ic3_2025 = _names("ic3_2025_crime_types.txt")
    for t in TAX.types:
        for m in t.ic3:
            if m.match == "none":
                continue
            assert m.category in ic3_2025, f"{t.id}: {m.category!r} is not an IC3 2025 crime type"
            assert m.source, f"{t.id}: IC3 mapping has no source"
            assert "IC3 2025" in m.source


def test_tech_support_uses_the_2025_ic3_name() -> None:
    assert [m.category for m in TAX.get("tech_support").ic3] == ["Tech/Customer Support"]


def test_ic3_tech_customer_support_is_part_of_both_overlapping_types() -> None:
    """IC3's Tech/Customer Support also covers fake customer support for companies."""
    for type_id in ("tech_support", "impersonation_business"):
        match = next(m for m in TAX.get(type_id).ic3 if m.category == "Tech/Customer Support")
        assert match.match == "part"
        assert "overlap" in (TAX.get(type_id).note or "")


def test_every_ftc_name_is_in_the_2024_data_book_and_cites_its_page() -> None:
    ftc_2024 = _names("ftc_2024_names.txt")
    for t in TAX.types:
        for m in t.ftc:
            if m.match == "none":
                continue
            name = f"{m.category} | {m.subcategory}" if m.subcategory else m.category
            assert name in ftc_2024, f"{t.id}: {name!r} is not in the FTC Data Book 2024"
            assert m.source, f"{t.id}: FTC mapping has no source"
            assert "Data Book 2024" in m.source


def test_the_taxonomy_is_verified_against_the_reports() -> None:
    assert TAX.verified_against_reports is True


def test_bank_impersonation_has_the_ftc_outside_check_as_a_ranking() -> None:
    note = TAX.get("impersonation_bank").note or ""
    assert "largest share of ~$1bn business impersonation (FTC, June 2026)" in note


def test_verified_needs_a_source_on_every_mapping(tmp_path: Path) -> None:
    def drop_one_source(d: dict) -> None:  # type: ignore[type-arg]
        del d["types"][0]["ftc"][0]["source"]

    with pytest.raises(TaxonomyError, match="have no source"):
        load_taxonomy(_write_variant(tmp_path, drop_one_source))


def test_verified_true_loads_when_every_mapping_has_a_source(tmp_path: Path) -> None:
    def add_sources(d: dict) -> None:  # type: ignore[type-arg]
        d["verified_against_reports"] = True
        for t in d["types"]:
            for m in (*t["ftc"], *t["ic3"]):
                if m["match"] != "none":
                    m["source"] = "some report, p. 1"

    assert load_taxonomy(_write_variant(tmp_path, add_sources)).verified_against_reports is True


def test_an_unverified_taxonomy_may_have_mappings_without_sources(tmp_path: Path) -> None:
    def unverified_without_sources(d: dict) -> None:  # type: ignore[type-arg]
        d["verified_against_reports"] = False
        for t in d["types"]:
            for m in (*t["ftc"], *t["ic3"]):
                m.pop("source", None)

    assert (
        load_taxonomy(_write_variant(tmp_path, unverified_without_sources)).verified_against_reports
        is False
    )
