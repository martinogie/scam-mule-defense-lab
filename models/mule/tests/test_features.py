"""Phase 5 step 2: daily mule features never look into the future."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pytest

from models.mule import features as F
from models.mule.features import (
    COLUMNS,
    DAY,
    FEATURES,
    Accounts,
    FeatureBuilder,
    KnownMules,
    build,
    day_files,
    main,
)

CUT = 45  # the day the leakage tests look at


@pytest.fixture(scope="module")
def run(small_run: Path) -> Path:
    return small_run


@pytest.fixture(scope="module")
def days(run: Path) -> list[pa.Table]:
    return [pq.read_table(p, columns=F.EVENT_COLUMNS) for p in day_files(run)]


def features_at(
    run: Path,
    days: list[pa.Table],
    d: int,
    *,
    accounts: Accounts | None = None,
    known: KnownMules | None = None,
) -> dict[str, np.ndarray]:
    accounts = accounts or Accounts.load(run / "bank" / "accounts.parquet")
    known = known or KnownMules.load(run / "bank" / "known_mules.parquet", accounts)
    b = FeatureBuilder(accounts, known)
    for k in range(d):
        b.add_day(k, days[k])
    return b.features(d)


def same(a: dict[str, np.ndarray], b: dict[str, np.ndarray]) -> bool:
    return a.keys() == b.keys() and all(np.array_equal(a[k], b[k]) for k in a)


def test_rows_are_open_unknown_accounts_with_a_new_sender(run: Path, days: list[pa.Table]) -> None:
    f = features_at(run, days, CUT)
    assert tuple(f) == COLUMNS
    assert len(f["account"]) > 0
    assert (f["new_senders_7"] >= 1).all()
    assert len(np.unique(f["account"])) == len(f["account"])
    for name in FEATURES:
        assert np.isfinite(f[name]).all(), name
    assert ((f["fwd_24h_share_7"] >= 0) & (f["fwd_24h_share_7"] <= 1)).all()
    assert (f["fwd_6h_share_7"] <= f["fwd_24h_share_7"] + 1e-6).all()
    accounts = Accounts.load(run / "bank" / "accounts.parquet")
    rows = accounts.index(f["account"])
    assert accounts.open_on(CUT)[rows].all()
    known = KnownMules.load(run / "bank" / "known_mules.parquet", accounts)
    assert not known.as_of(CUT, len(accounts))[rows].any()


def test_cut_off_dropping_later_events_changes_nothing(run: Path, days: list[pa.Table]) -> None:
    """Remove every event from day d on (and every account opened from day d on): day d's
    features are the same."""
    full = features_at(run, days, CUT)
    cut = [t.filter(pc.less(t["ts"], CUT * DAY)) for t in days]
    accounts = Accounts.load(run / "bank" / "accounts.parquet")
    keep = accounts.opened_day < CUT
    older = Accounts(
        *(
            getattr(accounts, k)[keep]
            for k in ("account", "is_business", "opened_day", "closed_day", "phone")
        )
    )
    assert len(older) < len(accounts)  # the run did open accounts later
    assert same(full, features_at(run, cut, CUT, accounts=older))


def made_up_known_list(run: Path, days: list[pa.Table], accounts: Accounts) -> KnownMules:
    """The small run learns few mules, so name some: bank accounts that paid day d's candidates
    in the month before it, half "learned" before day d and half after."""
    t = pa.concat_tables(days[CUT - 30 : CUT])
    payer = accounts.index(t["account"].to_numpy())
    payee = accounts.index(t["counterparty"].to_numpy())
    pay = (t["event_type"].to_numpy() == 0) & (payer >= 0) & (payee >= 0) & (payer != payee)
    chosen = np.unique(payer[pay])[:60]
    assert len(chosen) == 60
    when = np.where(np.arange(60) % 2 == 0, CUT * DAY - 3 * DAY, CUT * DAY + 3 * DAY)
    return KnownMules(chosen, when.astype(np.int64))


def test_known_mules_count_only_as_of_the_previous_day(run: Path, days: list[pa.Table]) -> None:
    """Remove every mule learn-event from day d on: day d's features don't change. Learning one
    a second before day d starts does change them (so the test can see a change)."""
    accounts = Accounts.load(run / "bank" / "accounts.parquet")
    known = made_up_known_list(run, days, accounts)
    nobody = KnownMules(np.empty(0, np.int64), np.empty(0, np.int64))
    full = features_at(run, days, CUT, accounts=accounts, known=known)
    assert not same(full, features_at(run, days, CUT, accounts=accounts, known=nobody))
    assert full["km_1hop_30"].sum() > 0
    early = known.known_ts < CUT * DAY
    trimmed = KnownMules(known.index[early], known.known_ts[early])
    assert same(full, features_at(run, days, CUT, accounts=accounts, known=trimmed))
    # Pretend the bank learned about one of day d's candidates just before day d.
    victim = int(accounts.index(full["account"][:1])[0])
    late = KnownMules(np.append(known.index, victim), np.append(known.known_ts, CUT * DAY - 1))
    changed = features_at(run, days, CUT, accounts=accounts, known=late)
    assert full["account"][0] not in changed["account"]
    # ... and learning it at the very start of day d (too late for day d) changes nothing.
    on_time = KnownMules(np.append(known.index, victim), np.append(known.known_ts, CUT * DAY))
    assert same(full, features_at(run, days, CUT, accounts=accounts, known=on_time))


def test_shuffling_time_changes_the_features(run: Path, days: list[pa.Table]) -> None:
    """The features depend on when things happened: shuffle the days and they change."""
    full = features_at(run, days, CUT)
    rng = np.random.default_rng(7)
    order = rng.permutation(CUT)
    shuffled = []
    for k, src in enumerate(order.tolist()):
        t = days[src]
        moved = pc.add(pc.subtract(t["ts"], src * DAY), k * DAY)
        shuffled.append(t.set_column(t.schema.get_field_index("ts"), "ts", moved))
    other = features_at(run, shuffled, CUT)
    assert not same(full, other)


def test_days_must_come_in_order(run: Path, days: list[pa.Table]) -> None:
    accounts = Accounts.load(run / "bank" / "accounts.parquet")
    b = FeatureBuilder(accounts, KnownMules.load(run / "bank" / "known_mules.parquet", accounts))
    with pytest.raises(ValueError, match="in order"):
        b.add_day(1, days[1])
    with pytest.raises(ValueError, match="from before"):
        b.add_day(0, days[1].set_column(0, "ts", pc.subtract(days[1]["ts"], 2 * DAY)))
    b.add_day(0, days[0])
    with pytest.raises(ValueError, match="right after"):
        b.features(5)


def test_features_never_read_the_truth() -> None:
    """Only the bank tree: no string in the code names the truth tables."""
    tree = ast.parse(Path(F.__file__).read_text(encoding="utf-8"))
    body = tree.body[1:]  # skip the module docstring
    texts = [
        n.value
        for top in body
        for n in ast.walk(top)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]
    assert not [t for t in texts if "truth" in t]


def test_build_writes_month_files(run: Path, tmp_path: Path) -> None:
    out = tmp_path / "features"
    s = build(run, out, first_day=30, log=False)
    files = sorted(out.glob("*.parquet"))
    assert [p.stem for p in files] == ["month=01", "month=02"]
    t = pa.concat_tables([pq.read_table(p) for p in files])
    assert t.num_rows == s["rows"] > 0
    assert tuple(t.column_names) == COLUMNS
    assert int(pc.min(t["day"]).as_py()) == 30
    assert json.loads((out / "summary.json").read_text(encoding="utf-8"))["rows"] == s["rows"]
    with pytest.raises(FileExistsError):
        build(run, out, log=False)


def test_command_line(run: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "cli"
    assert main(["--run", str(run), "--out", str(out), "--days", "95"]) == 0
    assert "rows" in capsys.readouterr().out


def snapshot_at(
    run: Path, days: list[pa.Table], d: int, accounts: Accounts | None = None
) -> dict[str, np.ndarray]:
    accounts = accounts or Accounts.load(run / "bank" / "accounts.parquet")
    b = FeatureBuilder(accounts, KnownMules.load(run / "bank" / "known_mules.parquet", accounts))
    for k in range(d):
        b.add_day(k, days[k])
    b.features(d)
    return b.snapshot()


def test_snapshot_has_links_features_and_no_future(run: Path, days: list[pa.Table]) -> None:
    snap = snapshot_at(run, days, CUT)
    assert len(snap["src"]) == len(snap["dst"]) == len(snap["edge"]) > 0
    assert snap["x"].shape == (len(snap["node_account"]), len(FEATURES))
    age = snap["edge"][:, 2] * F.LONG
    assert (age >= 0).all()
    assert (age <= F.LONG).all()
    assert set(np.unique(snap["edge"][:, 4])) <= {0.0, 1.0}
    # Every candidate of the day is a node, with the same features as its row.
    rows = features_at(run, days, CUT)
    ours_acc, ours_x = snap["node_account"][snap["node_ours"]], snap["x"][snap["node_ours"]]
    pos = np.searchsorted(ours_acc, rows["account"])  # the bank's own nodes come first, sorted
    assert np.array_equal(ours_acc[pos], rows["account"])
    assert np.allclose(ours_x[pos, 0], rows["age_days"])
    # Cut-off: dropping events from day CUT on (and later accounts) gives the same snapshot.
    cut = [t.filter(pc.less(t["ts"], CUT * DAY)) for t in days]
    accounts = Accounts.load(run / "bank" / "accounts.parquet")
    keep = accounts.opened_day < CUT
    older = Accounts(*(getattr(accounts, k)[keep] for k in accounts.__dataclass_fields__))
    other = snapshot_at(run, cut, CUT, accounts=older)
    ours = snap["node_ours"]
    assert np.array_equal(snap["node_account"][ours], other["node_account"][other["node_ours"]])
    assert np.array_equal(snap["x"][ours], other["x"][other["node_ours"]])
    assert edges_by_id(snap) == edges_by_id(other)


def edges_by_id(snap: dict[str, np.ndarray]) -> list[tuple[int, int, tuple[float, ...]]]:
    """Links written with account ids, not row numbers (those shift when accounts are left out)."""
    ids = snap["node_account"]
    return sorted(
        (int(ids[s]), int(ids[t]), tuple(e.tolist()))
        for s, t, e in zip(snap["src"], snap["dst"], snap["edge"], strict=True)
    )


def test_snapshots_from_both_routes_match(run: Path, tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    build(run, tmp_path / "f", first_day=30, last_day=50, log=False, snapshots=a)
    assert F.build_snapshots(run, b, first_day=30, last_day=50) == 3
    names = sorted(p.name for p in a.glob("*.npz"))
    assert (
        names
        == sorted(p.name for p in b.glob("*.npz"))
        == [
            "day=0030.npz",
            "day=0037.npz",
            "day=0044.npz",
        ]
    )
    for name in names:
        x, y = np.load(a / name), np.load(b / name)
        assert all(np.array_equal(x[k], y[k]) for k in x.files)


def test_command_line_snapshots(run: Path, tmp_path: Path) -> None:
    out = tmp_path / "s"
    assert (
        main(
            [
                "--run",
                str(run),
                "--out",
                str(out),
                "--days",
                "40",
                "--first-day",
                "30",
                "--snapshots-only",
            ]
        )
        == 0
    )
    assert len(list((tmp_path / "s-snapshots").glob("*.npz"))) == 2
    assert (
        main(
            [
                "--run",
                str(run),
                "--out",
                str(out),
                "--days",
                "40",
                "--first-day",
                "30",
                "--snapshots",
            ]
        )
        == 0
    )
    assert (tmp_path / "s" / "month=02.parquet").exists() or list(out.glob("*.parquet"))
