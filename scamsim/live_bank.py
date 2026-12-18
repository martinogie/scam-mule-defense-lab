"""The bank's live policy for the Phase 4 warning experiment (Phase 4 step 2).

This replaces the Phase 2 stand-in rules (scamsim/bank.py) when a run is made with
`Simulation(config, bank_factory=LiveBank.factory(...))`. Without it, every Phase 2 and Phase 3
run behaves exactly as before.

**Scoring, as it happens.** The bank keeps the same small memory the scam model's features were
built from (features/online.py) and scores every outgoing payment with the frozen Phase 3 model
and its Phase 4 calibration: the chance the payment is reported as a scam or fraud within 60 days.
The engine shows the bank each intra-day step's events in time order (all plug-ins together), so
a payment is scored only on what happened before it, as a live system would.
One small difference from the offline features, measured in the step 2 review: a payment the
bank stopped (held and not released, blocked, or abandoned after a warning) is still in the
bank's memory, because the bank saw the attempt; the offline features, built from the written
run, never see it.

**Risk bands** (cut-offs: models/scam/live_bands.py, from the tune months):
- low: allowed;
- elevated and high: warned, and these are the experiment's payments;
- very high: always held and called, never randomised (nobody gets less protection than today).

The bank acts only on fast, final rails (wire, P2P, RTP, FedNow), as the stand-in did. Payments on
ACH and checks are scored but allowed. A payee named in a customer's report is still blocked.

**Arms.** A customer gets an arm the first time one of their payments is warned during the
experiment, and keeps it (sticky). Arms are dealt in shuffled blocks of three within each stratum
of risk band x predicted scam group (the band and group of that first warned payment), so each
stratum's arms stay within one customer of each other. Before the experiment starts (warm-up),
every warning is today's generic warning (arm A) and nobody is assigned.

The bank never sees the hidden truth: like scamsim/bank.py, this module must not import
scamsim.truth (scamsim/tests/test_truth.py checks).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

from features.definitions import NAMES
from features.online import Accounts, OnlineFeatures
from scamsim.bank import FINAL_RAILS, Action, Bank
from scamsim.events import EventBatch
from scamsim.randomness import stream
from scamsim.scam_groups import NO_GROUP, predict_group
from scamsim.world import AccountKind, World

Floats = npt.NDArray[np.float64]
Int8Array = npt.NDArray[np.int8]


class RiskBand(IntEnum):
    LOW = 0
    ELEVATED = 1
    HIGH = 2
    VERY_HIGH = 3


class Scorer(Protocol):
    def score(self, x: Floats) -> Floats: ...


@dataclass(frozen=True)
class PolicySettings:
    """Probability cut-offs (calibrated chance of a report within 60 days) and timing."""

    elevated_from: float  # warned from here (top 1% of payments on the tune months)
    high_from: float  # a separate stratum from here (top 0.5%)
    very_high_from: float  # always held from here (top 0.1%)
    experiment_from_day: int = 0  # warm-up before this day: generic warning, no assignment
    block_reported_payees: bool = True

    def __post_init__(self) -> None:
        if not 0 < self.elevated_from <= self.high_from <= self.very_high_from <= 1:
            raise ValueError("cut-offs must rise: 0 < elevated <= high <= very high <= 1")
        if self.experiment_from_day < 0:
            raise ValueError("experiment_from_day can't be negative")

    def band(self, p: Floats) -> npt.NDArray[np.int8]:
        return np.where(
            p >= self.very_high_from,
            RiskBand.VERY_HIGH,
            np.where(
                p >= self.high_from,
                RiskBand.HIGH,
                np.where(p >= self.elevated_from, RiskBand.ELEVATED, RiskBand.LOW),
            ),
        ).astype(np.int8)


class ArmAssigner:
    """Sticky arms, dealt in shuffled blocks of three within each stratum (band x group)."""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.arm: dict[int, int] = {}  # customer -> arm
        self.stratum: dict[int, tuple[int, int]] = {}  # customer -> (band, group) when assigned
        self._dealt: dict[tuple[int, int], int] = {}  # stratum -> customers assigned so far
        self._block: dict[tuple[int, int], list[int]] = {}

    def assign(self, customer: int, band: int, group: int) -> int:
        if customer in self.arm:
            return self.arm[customer]
        key = (band, group)
        n = self._dealt.get(key, 0)
        if n % 3 == 0:  # a new shuffled block of A, B, C for this stratum
            rng = stream(self.seed, "arms", band, group, n // 3)
            self._block[key] = [int(a) for a in rng.permutation(3)]
        arm = self._block[key][n % 3]
        self._dealt[key] = n + 1
        self.arm[customer], self.stratum[customer] = arm, key
        return arm

    def counts(self) -> dict[tuple[int, int], list[int]]:
        """Customers per arm in each stratum."""
        out: dict[tuple[int, int], list[int]] = {}
        for c, key in self.stratum.items():
            out.setdefault(key, [0, 0, 0])[self.arm[c]] += 1
        return out


class _SameNumbers:
    """The bank's memory uses the simulator's own account numbers (no neutral ids needed)."""

    def __call__(self, accounts: Any) -> npt.NDArray[np.int64]:
        return np.asarray(accounts, dtype=np.int64)


def bank_memory(world: World) -> OnlineFeatures:
    """A fresh feature memory over the bank's own accounts (customers and businesses)."""
    from features.build import preset_payees  # local: features.build imports the engine

    ours = np.concatenate(
        [
            world.accounts.ids(kind=AccountKind.CUSTOMER),
            world.accounts.ids(kind=AccountKind.BUSINESS),
        ]
    )
    opened = world.accounts.opened_day(ours)
    payer, payee = preset_payees(world, _SameNumbers())  # type: ignore[arg-type]
    accounts = Accounts(
        dict(zip(ours.tolist(), opened.tolist(), strict=True)),
        frozenset(zip(payer.tolist(), payee.tolist(), strict=True)),
    )
    return OnlineFeatures(accounts, world.config.start_date)


@dataclass
class LiveDecisions:
    """The decision for every event of a step (aligned with the events)."""

    action: Int8Array
    arm: Int8Array
    group: Int8Array
    band: Int8Array
    score: Floats
    features: npt.NDArray[np.float64]  # one row per event (NaN where not scored), NAMES order


class LiveBank(Bank):
    live = True

    def __init__(
        self,
        world: World,
        seed: int,
        scorer: Scorer,
        settings: PolicySettings,
        keep_features: bool = False,
    ) -> None:
        super().__init__(world, seed)
        self.scorer, self.settings = scorer, settings
        self.memory = bank_memory(world)
        self.assigner = ArmAssigner(seed)
        self.keep_features = keep_features  # tests: keep every scored payment's features
        self.features: list[dict[str, np.ndarray]] = []
        # The features of each payment the bank decided on, in the same order as its decisions
        # (the experiment's covariates for the uplift model, Phase 4 step 7).
        self.decision_features: list[npt.NDArray[np.float64]] = []

    @staticmethod
    def factory(
        scorer: Scorer, settings: PolicySettings, keep_features: bool = False
    ) -> Callable[[World, int], LiveBank]:
        return LiveBankFactory(scorer, settings, keep_features)

    def decide_events(self, e: EventBatch) -> LiveDecisions:
        """Score and decide one step's events, given in time order (all plug-ins together)."""
        n = len(e)
        out = LiveDecisions(
            action=np.zeros(n, np.int8),
            arm=np.full(n, -1, np.int8),
            group=np.full(n, NO_GROUP, np.int8),
            band=np.full(n, -1, np.int8),
            score=np.full(n, -1.0),
            features=np.full((n, len(NAMES)), np.nan),
        )
        if n == 0:
            return out
        events: dict[str, np.ndarray] = {
            "event_id": np.arange(n, dtype=np.int64),
            "ts": e.ts,
            "event_type": e.event_type,
            "account": e.account_id,
            "counterparty": e.counterparty_id,
            "amount_cents": e.amount_cents,
            "rail": e.rail,
            "device": e.device,
            "on_call": e.on_call,
            "remote_access": e.remote_access,
            "confirm_s": e.confirm_s,
            "pasted": e.pasted,
        }
        table = self.memory.day(events)  # scores first, then remembers, second by second
        rows = table["event_id"]
        if not len(rows):
            return out
        if self.keep_features:
            self.features.append(table)
        x = np.column_stack([table[k] for k in NAMES])
        out.features[rows] = x
        p = np.asarray(self.scorer.score(x), np.float64)
        band = self.settings.band(p)
        out.score[rows], out.band[rows] = p, band
        s = self.settings
        for j in np.flatnonzero(np.isin(e.rail[rows], FINAL_RAILS)).tolist():
            k = int(rows[j])
            payer, payee = int(e.account_id[k]), int(e.counterparty_id[k])
            if s.block_reported_payees and payee in self.blocklist:
                act = Action.BLOCK
            elif band[j] == RiskBand.VERY_HIGH:
                act = Action.HOLD
            elif band[j] >= RiskBand.ELEVATED:
                act = Action.WARN
            else:
                continue
            out.action[k] = act
            out.group[k] = predict_group(
                e.on_call[k],
                e.remote_access[k],
                table["prior_payments_to_payee"][j],
                e.amount_cents[k],
            )[()]
            if act == Action.WARN:
                if int(e.ts[k]) // 86_400 < s.experiment_from_day:
                    out.arm[k] = 0  # warm-up: today's generic warning, nobody assigned
                else:
                    out.arm[k] = self.assigner.assign(payer, int(band[j]), int(out.group[k]))
        return out

    def record_features(self, rows: npt.NDArray[np.int64], features: Floats) -> None:
        if len(rows):
            self.decision_features.append(features[rows])

    def decide(self, batch: EventBatch) -> tuple[Int8Array, Int8Array, Int8Array]:
        raise RuntimeError("the live bank decides whole steps in time order (decide_events)")

    def commit(self, now: int) -> None:
        """End of a step: payees reported this step are blocked from the next one."""
        self.blocklist.update(self._reported)
        self._reported.clear()


@dataclass(frozen=True)
class LiveBankFactory:
    """Makes the live bank once the world exists (a class, not a closure, so checkpoints can
    save the simulation that holds it)."""

    scorer: Scorer
    settings: PolicySettings
    keep_features: bool = False

    def __call__(self, world: World, seed: int) -> LiveBank:
        return LiveBank(world, seed, self.scorer, self.settings, self.keep_features)
