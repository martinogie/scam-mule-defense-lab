"""The hidden truth: the warning effects load and behave sensibly; only allowed code reads them."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from scamsim.scams import TYPES
from scamsim.truth import ARMS, EFFECTS_FILE, load_effects

ROOT = Path(__file__).resolve().parents[2]
# Code that must never see the truth: the models and everything the bank itself runs.
FORBIDDEN_DIRS = ("models", "features", "serving", "streaming", "casemgmt")
FORBIDDEN_FILES = ("scamsim/bank.py", "scamsim/labels.py", "scamsim/live_bank.py")


def imports_truth(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""] + [f"{node.module}.{a.name}" for a in node.names]
        else:
            continue
        if any(n == "scamsim.truth" or n.startswith("scamsim.truth.") for n in names):
            return True
    return False


def forbidden_files() -> list[Path]:
    files = [ROOT / f for f in FORBIDDEN_FILES]
    for d in FORBIDDEN_DIRS:
        files += sorted((ROOT / d).rglob("*.py")) if (ROOT / d).exists() else []
    return files


def test_models_and_the_bank_never_import_the_truth() -> None:
    files = forbidden_files()
    assert ROOT / "scamsim/bank.py" in files
    offenders = [f.relative_to(ROOT).as_posix() for f in files if imports_truth(f)]
    assert offenders == []


def test_the_import_check_would_catch_an_offender(tmp_path: Path) -> None:
    for line in (
        "import scamsim.truth",
        "from scamsim.truth import load_effects",
        "from scamsim import truth",
    ):
        bad = tmp_path / "bad.py"
        bad.write_text(line + "\n", encoding="utf-8")
        assert imports_truth(bad), line
    good = tmp_path / "good.py"
    good.write_text("from scamsim.bank import Bank\n", encoding="utf-8")
    assert not imports_truth(good)


def test_the_effects_file_lives_inside_the_truth_package() -> None:
    assert EFFECTS_FILE.parent.name == "truth"
    assert EFFECTS_FILE.exists()


def test_every_arm_has_an_effect_for_every_scam_type() -> None:
    t = load_effects()
    for arm in ARMS:
        assert set(t.stop_when_warned[arm]) == {ty.id for ty in TYPES}


def test_stronger_warnings_work_better_for_every_type() -> None:
    t = load_effects()
    for ty in TYPES:
        a, b, c = (t.stop_when_warned[arm][ty.id] for arm in ARMS)
        assert 0 < a <= b <= c < 1, ty.id


def test_romance_and_investment_victims_are_hardest_to_stop() -> None:
    t = load_effects()
    specific = t.stop_when_warned["specific"]
    hardest = sorted(specific, key=lambda k: specific[k])[:2]
    assert set(hardest) == {"romance", "investment"}


def test_coaching_and_old_age_make_warnings_weaker() -> None:
    t = load_effects()
    plain = t.stop_chance(1, "impersonation_bank", coached=False, age_band=3)
    assert t.stop_chance(1, "impersonation_bank", coached=True, age_band=3) == pytest.approx(
        plain * t.coaching_multiplier
    )
    assert t.stop_chance(1, "impersonation_bank", coached=False, age_band=6) < plain
    assert t.coaching_multiplier < 1


def test_genuine_customers_are_put_off_more_by_a_delay() -> None:
    t = load_effects()
    g = [t.genuine_gives_up[arm] for arm in ARMS]
    assert g[0] <= g[1] <= g[2] < 0.2


def test_a_specific_warning_for_the_wrong_group_falls_back_to_the_generic_one() -> None:
    """Approved 16 Dec 2026: mismatched arm B = generic x mismatch factor; arm C also keeps the
    delay's own benefit. The generic arm and matched warnings are unchanged."""
    t = load_effects()
    assert 0.7 <= t.mismatch_factor <= 1.0
    assert 0.05 <= t.wrong_reported_type_rate <= 0.20
    w = t.stop_when_warned
    for kind in w["generic"]:
        generic, specific = w["generic"][kind], w["specific"][kind]
        delay = w["specific_delay"][kind]

        def chance(arm: int, matched: bool, kind: str = kind) -> float:
            return t.stop_chance(arm, kind, coached=False, age_band=-1, matched=matched)

        assert chance(0, matched=False) == chance(0, matched=True)
        assert chance(1, matched=True) == pytest.approx(min(1.0, specific))
        assert chance(1, matched=False) == pytest.approx(min(1.0, generic * t.mismatch_factor))
        assert chance(2, matched=False) == pytest.approx(
            min(1.0, generic * t.mismatch_factor + max(0.0, delay - specific))
        )
