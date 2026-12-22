"""Phase 5 step 5: GraphSAGE, the graph challenger for mule detection (torch, CPU only).

    uv run python -m models.mule.graphsage --run data/sim/full-seed20261129-24m

In plain words. Once a week the feature builder saves a snapshot of the last 30 days of payments
(models/mule/features.py `snapshot`): who paid whom, how often, how much, how old each link is,
and every account's features that day. GraphSAGE lets each account "listen" to its neighbours twice
over (two layers): an account learns from the accounts it swaps money with, and from theirs. The
result is a short summary of each account's surroundings (an "embedding"). Each day's candidates
are then scored from their own features that day plus the embedding from the latest snapshot taken
before or on that day, so nothing comes from the future.

The layer is written out in plain torch (no torch-geometric): a message from neighbour j to
account i mixes j's summary with the link's details (count, dollars, age, brand-new, direction);
i averages its messages and adds its own summary. Settings are fixed in advance
(docs/model_cards/mule_selection_rule.md): no search. Trained on the snapshot days of the mature
build months only, with the same bank-visible labels as LightGBM.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pyarrow as pa
import pyarrow.parquet as pq
import torch
from torch import nn

from models.mule.data import Split, labels, matrix, read_days, read_rows
from models.mule.features import COMMUNITY_EVERY, FEATURES
from models.mule.timeline import RunInfo

SETTINGS: dict[str, Any] = {
    "hidden": 32,
    "layers": 2,
    "epochs": 8,
    "learning_rate": 0.005,
    "weight_decay": 1e-4,
    "seed": 0,
}
EDGE_COLUMNS = ("log_payments", "log_dollars", "age_share_of_30_days", "brand_new", "money_in")


def snapshot_files(folder: Path) -> dict[int, Path]:
    return {int(p.stem.split("=")[1]): p for p in sorted(folder.glob("day=*.npz"))}


@dataclass
class Scaler:
    """log(1 + x), then centred and scaled with the build months' figures."""

    mean: npt.NDArray[np.float32]
    std: npt.NDArray[np.float32]

    @staticmethod
    def fit(x: npt.NDArray[np.float32]) -> Scaler:
        z = np.log1p(np.maximum(x, 0))
        return Scaler(
            z.mean(axis=0).astype(np.float32), np.maximum(z.std(axis=0), 1e-6).astype(np.float32)
        )

    def __call__(self, x: npt.NDArray[np.float32]) -> torch.Tensor:
        z = (np.log1p(np.maximum(x, 0)) - self.mean) / self.std
        return torch.from_numpy(z.astype(np.float32))


@dataclass
class Graph:
    """One snapshot, ready for torch: links both ways, flagged by direction."""

    day: int
    account: npt.NDArray[np.int64]  # node ids (the bank's own accounts first, sorted)
    ours: npt.NDArray[np.bool_]
    x: torch.Tensor  # scaled features, plus an "outsider" flag
    src: torch.Tensor
    dst: torch.Tensor
    edge: torch.Tensor

    @staticmethod
    def load(path: Path, scaler: Scaler) -> Graph:
        z = np.load(path)
        ours = z["node_ours"]
        x = scaler(z["x"])
        x[torch.from_numpy(~ours)] = 0.0
        x = torch.cat([x, torch.from_numpy((~ours).astype(np.float32))[:, None]], dim=1)
        src, dst, e = z["src"].astype(np.int64), z["dst"].astype(np.int64), z["edge"]
        back = e.copy()
        back[:, 4] = 1 - back[:, 4]  # seen from the other end, money went the other way
        return Graph(
            day=int(z["day"][0]),
            account=z["node_account"],
            ours=ours,
            x=x,
            # A message goes from the other end to the account it describes.
            src=torch.from_numpy(np.concatenate([dst, src])),
            dst=torch.from_numpy(np.concatenate([src, dst])),
            edge=torch.from_numpy(np.concatenate([e, back]).astype(np.float32)),
        )

    def rows_of(self, account: npt.NDArray[np.int64]) -> npt.NDArray[np.int64]:
        """Node row of each of the bank's accounts, or -1 if it is not in this snapshot."""
        own = self.account[self.ours]
        pos = np.minimum(np.searchsorted(own, account), max(len(own) - 1, 0))
        found = own[pos] == account if len(own) else np.zeros(len(account), bool)
        return np.where(found, pos, -1).astype(np.int64)


class SageLayer(nn.Module):
    def __init__(self, d_in: int, d_edge: int, d_out: int) -> None:
        super().__init__()
        self.own = nn.Linear(d_in, d_out)
        self.message = nn.Linear(d_in + d_edge, d_out)

    def forward(self, h: torch.Tensor, g: Graph) -> torch.Tensor:
        m = self.message(torch.cat([h[g.src], g.edge], dim=1))
        total = torch.zeros(h.shape[0], m.shape[1]).index_add_(0, g.dst, m)
        count = torch.zeros(h.shape[0]).index_add_(0, g.dst, torch.ones(len(g.dst)))
        mean = total / count.clamp(min=1.0)[:, None]  # no neighbours: no message
        return torch.relu(self.own(h) + mean)


class MuleSage(nn.Module):
    def __init__(self, n_features: int, hidden: int, layers: int) -> None:
        super().__init__()
        dims = [n_features + 1] + [hidden] * layers
        self.layers = nn.ModuleList(
            SageLayer(a, len(EDGE_COLUMNS), b) for a, b in itertools.pairwise(dims)
        )
        self.head = nn.Sequential(
            nn.Linear(n_features + hidden + 1, hidden), nn.ReLU(), nn.Linear(hidden, 1)
        )

    def embed(self, g: Graph) -> torch.Tensor:
        h = g.x
        for layer in self.layers:
            h = layer(h, g)
        return h

    def score(self, z: torch.Tensor, rows: torch.Tensor, x_day: torch.Tensor) -> torch.Tensor:
        """Logit per candidate: its features that day plus its snapshot embedding (zeros and a
        flag if it was not in the snapshot)."""
        found = rows >= 0
        emb = torch.zeros(len(rows), z.shape[1])
        emb[found] = z[rows[found]]
        missing = (~found).float()[:, None]
        out: torch.Tensor = self.head(torch.cat([x_day, emb, missing], dim=1)).squeeze(1)
        return out


def _targets(
    t: pa.Table, day: int, known: pa.Table
) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.float32], npt.NDArray[np.int64]]:
    acc = t["account"].to_numpy()
    y = labels(
        np.full(len(acc), day, dtype=np.int64),
        acc,
        known["account"].to_numpy(),
        known["known_ts"].to_numpy(),
    )
    return acc, matrix(t), y


def fit(
    run: Path, features: Path, snapshots: Path, log: bool = True
) -> tuple[MuleSage, Scaler, dict[str, Any]]:
    split = Split.of(RunInfo.load(run))
    lo, hi = split.build[0], split.mature_build_end()
    files = {d: p for d, p in snapshot_files(snapshots).items() if lo <= d < hi}
    if not files:
        raise ValueError(f"no snapshots in the mature build days {lo}-{hi} in {snapshots}")
    rows = read_days(features, sorted(files))  # only the snapshot days: much less memory
    days = rows["day"].to_numpy()
    scaler = Scaler.fit(matrix(rows))
    known = pq.read_table(run / "bank" / "known_mules.parquet")
    torch.manual_seed(SETTINGS["seed"])
    torch.set_num_threads(max(torch.get_num_threads(), 1))
    model = MuleSage(len(FEATURES), SETTINGS["hidden"], SETTINGS["layers"])
    opt = torch.optim.Adam(
        model.parameters(), lr=SETTINGS["learning_rate"], weight_decay=SETTINGS["weight_decay"]
    )
    loss_fn = nn.BCEWithLogitsLoss()
    # One snapshot in memory at a time (each is about 100 MB): read it again for every step.
    batches: dict[int, tuple[npt.NDArray[np.int64], torch.Tensor, torch.Tensor]] = {}
    positives = 0
    for d in files:
        acc, x_np, y_np = _targets(rows.filter(pa.array(days == d)), d, known)
        positives += int(y_np.sum())
        batches[d] = (acc, scaler(x_np), torch.from_numpy(y_np.astype(np.float32)))
    order_rng = np.random.default_rng(SETTINGS["seed"])
    history = []
    start = time.time()
    for epoch in range(SETTINGS["epochs"]):
        total = 0.0
        for d in order_rng.permutation(sorted(files)).tolist():
            acc, x, y = batches[d]
            g = Graph.load(files[d], scaler)
            r = torch.from_numpy(g.rows_of(acc))
            opt.zero_grad()
            loss = loss_fn(model.score(model.embed(g), r, x), y)
            loss.backward()
            opt.step()
            total += float(loss.detach()) * len(y)
        mean = total / sum(len(b[2]) for b in batches.values())
        history.append(round(mean, 5))
        if log:
            print(f"epoch {epoch + 1}: loss {mean:.5f}, {time.time() - start:.0f} s", flush=True)
    info = {
        "settings": SETTINGS,
        "edge_inputs": EDGE_COLUMNS,
        "snapshots_trained_on": len(files),
        "rows_trained_on": int(sum(len(b[2]) for b in batches.values())),
        "positive_rows": positives,
        "loss_by_epoch": history,
        "train_seconds": round(time.time() - start, 1),
    }
    return model, scaler, info


@torch.no_grad()
def score(
    model: MuleSage,
    scaler: Scaler,
    features: Path,
    snapshots: Path,
    days: tuple[int, int],
    out: Path,
) -> int:
    """Score every candidate row in `days` with the latest snapshot on or before its day."""
    model.eval()
    rows = read_rows(features, days)
    day = rows["day"].to_numpy()
    acc = rows["account"].to_numpy()
    x = scaler(matrix(rows))
    s = np.zeros(len(day))
    snaps = snapshot_files(snapshots)
    snap_days = np.array(sorted(snaps))
    which = snap_days[np.searchsorted(snap_days, day, side="right") - 1]
    if (np.searchsorted(snap_days, day, side="right") == 0).any():
        raise ValueError("a row comes before the first snapshot")
    if (day - which >= COMMUNITY_EVERY).any():
        raise ValueError("a weekly snapshot is missing (a row's latest is over 7 days old)")
    for sd in np.unique(which).tolist():
        g = Graph.load(snaps[sd], scaler)
        z = model.embed(g)
        m = which == sd
        r = torch.from_numpy(g.rows_of(acc[m]))
        s[m] = torch.sigmoid(model.score(z, r, x[torch.from_numpy(m)])).numpy()
    pq.write_table(pa.table({"day": rows["day"], "account": rows["account"], "score": s}), out)
    return len(s)


def save(model: MuleSage, scaler: Scaler, path: Path) -> str:
    torch.save(
        {"state": model.state_dict(), "mean": scaler.mean, "std": scaler.std, "settings": SETTINGS},
        path,
    )
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> tuple[MuleSage, Scaler]:
    blob = torch.load(path, weights_only=False)
    s = blob["settings"]
    model = MuleSage(len(FEATURES), s["hidden"], s["layers"])
    model.load_state_dict(blob["state"])
    return model, Scaler(blob["mean"], blob["std"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, default=Path("data/sim/full-seed20261129-24m"))
    parser.add_argument("--features", type=Path, default=None)
    parser.add_argument("--snapshots", type=Path, default=None)
    parser.add_argument("--models", type=Path, default=Path("data/models/mule"))
    parser.add_argument("--period", choices=("build", "tune"), default="tune")
    parser.add_argument("--json", type=Path, default=Path("docs/experiments/phase5_graphsage.json"))
    parser.add_argument("--step", choices=("both", "fit", "score"), default="both")
    args = parser.parse_args(argv)
    features = args.features or Path("data/features") / f"mule-{args.run.name}"
    snapshots = args.snapshots or features.parent / f"{features.name}-snapshots"
    args.models.mkdir(parents=True, exist_ok=True)
    model_file = args.models / f"graphsage-{args.run.name}.pt"
    if args.step == "score":  # the model fitted earlier (`--step fit`)
        model, scaler = load(model_file)
        info = json.loads(args.json.read_text(encoding="utf-8"))
    else:
        model, scaler, info = fit(args.run, features, snapshots)
        info["model_sha256"] = save(model, scaler, model_file)
    info["note"] = "All figures come from the calibrated simulation (synthetic data)."
    out = args.models / f"graphsage-{args.run.name}-{args.period}-scores.parquet"
    if args.step != "fit":
        split = Split.of(RunInfo.load(args.run))
        days = getattr(split, args.period)
        info["scored_rows"] = score(model, scaler, features, snapshots, days, out)
    args.json.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(f"trained on {info['rows_trained_on']:,} rows; step {args.step} done")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
