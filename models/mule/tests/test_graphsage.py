"""Phase 5 step 5: GraphSAGE trains on weekly snapshots and scores daily candidates."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq
import pytest
import torch

from models.mule import data, graphsage
from models.mule.data import matrix, read_rows
from models.mule.features import FEATURES, build
from models.mule.graphsage import Graph, MuleSage, Scaler
from models.mule.timeline import RunInfo


@pytest.fixture(scope="module")
def built(small_run: Path, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    folder = tmp_path_factory.mktemp("sage")
    features, snaps = folder / "f", folder / "s"
    build(small_run, features, first_day=20, log=False, snapshots=snaps)
    return features, snaps


def fake_labels(
    day: npt.NDArray[np.int64], account: npt.NDArray[np.int64], ka: object, kt: object
) -> npt.NDArray[np.int64]:
    # The small run learns too few mules to train on: any fixed split of accounts will do.
    return np.asarray(account % 5 == 0, dtype=np.int64)


def test_graphsage_trains_and_scores(
    small_run: Path, built: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    features, snaps = built
    monkeypatch.setattr(data, "LABEL_DAYS", 10)
    monkeypatch.setattr(graphsage, "labels", fake_labels)
    monkeypatch.setitem(graphsage.SETTINGS, "epochs", 2)
    out, models = tmp_path / "info.json", tmp_path / "m"
    args = ["--run", str(small_run), "--features", str(features), "--snapshots", str(snaps)]
    args += ["--models", str(models), "--period", "build", "--json", str(out)]
    assert graphsage.main([*args, "--step", "fit"]) == 0
    assert "scored_rows" not in json.loads(out.read_text(encoding="utf-8"))
    assert graphsage.main([*args, "--step", "score"]) == 0
    info = json.loads(out.read_text(encoding="utf-8"))
    assert info["snapshots_trained_on"] >= 2
    assert len(info["loss_by_epoch"]) == 2
    scores = pq.read_table(next(models.glob("*-scores.parquet")))
    assert scores.column_names == ["day", "account", "score"]
    assert scores.num_rows == info["scored_rows"] > 0
    s = scores["score"].to_numpy()
    assert ((s > 0) & (s < 1)).all()
    # The saved model gives the same scores back.
    model, scaler = graphsage.load(next(models.glob("*.pt")))
    again = tmp_path / "again.parquet"
    split = data.Split.of(RunInfo.load(small_run))
    graphsage.score(model, scaler, features, snaps, split.build, again)
    assert np.allclose(pq.read_table(again)["score"].to_numpy(), s)


def test_neighbours_change_the_embedding(built: tuple[Path, Path]) -> None:
    features, snaps = built
    scaler = Scaler.fit(matrix(read_rows(features, (0, 100))))
    g = Graph.load(next(iter(graphsage.snapshot_files(snaps).values())), scaler)
    torch.manual_seed(0)
    model = MuleSage(len(FEATURES), 8, 2)
    with torch.no_grad():
        before = model.embed(g)
        node = int(g.dst[0])
        neighbour = int(g.src[0])
        g.x[neighbour] += 5.0
        after = model.embed(g)
    assert not torch.allclose(before[node], after[node])
    lonely = np.setdiff1d(np.arange(len(g.account)), np.concatenate([g.src, g.dst]))
    if len(lonely):  # an account with no links hears nothing from anyone
        assert torch.allclose(before[lonely], after[lonely])


def test_rows_before_the_first_snapshot_are_refused(
    built: tuple[Path, Path], tmp_path: Path
) -> None:
    features, snaps = built
    scaler = Scaler.fit(matrix(read_rows(features, (0, 100))))
    model = MuleSage(len(FEATURES), 8, 2)
    files = graphsage.snapshot_files(snaps)
    first = min(files)
    later = tmp_path / "later"
    later.mkdir()
    for d, p in files.items():
        if d > first:  # without the first snapshot, the first week's rows have none before them
            shutil.copy(p, later / p.name)
    with pytest.raises(ValueError, match="before the first snapshot"):
        graphsage.score(model, scaler, features, later, (0, 100), tmp_path / "x.parquet")
    gap = tmp_path / "gap"
    gap.mkdir()
    for d, p in files.items():
        if d != first + 7:  # one week missing in the middle
            shutil.copy(p, gap / p.name)
    with pytest.raises(ValueError, match="snapshot is missing"):
        graphsage.score(model, scaler, features, gap, (0, 100), tmp_path / "z.parquet")
    with pytest.raises(ValueError, match="no feature rows"):
        graphsage.score(model, scaler, features, snaps, (0, first), tmp_path / "y.parquet")


def test_no_snapshots_in_build_days(
    small_run: Path, built: tuple[Path, Path], tmp_path: Path
) -> None:
    features, _ = built
    with pytest.raises(ValueError, match="no snapshots"):
        graphsage.fit(small_run, features, tmp_path / "empty")
