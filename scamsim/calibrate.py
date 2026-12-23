"""Calibration across seeds (Phase 2 step 8): every target, judged by the average of full runs.

    uv run python -m scamsim.calibrate --size full --seeds 5
    uv run python -m scamsim.calibrate --size full --seeds 20 --tail-only   # tail-driven targets

Martins' rule (1 Dec 2026): CI checks the calibration SETTINGS exactly on a fixed large sample,
plus a small dev run for structure only (every target is mapped to its CI check in CI_CHECKS, and a
test fails if one is missing). The full run uses 5 seeds; each target is judged by the AVERAGE
across seeds, and the min-max across seeds is reported as a range. Tolerances are never widened.

For each seed it also reports the warning experiment's eligible scam cases per arm (Phase 4
sample size), including the smallest arm.

Writes docs/reviews/phase2_calibration_5seeds.md. Every figure comes from the calibrated simulation.
"""

from __future__ import annotations

import argparse
import time
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from scamsim.bank import Action
from scamsim.calibration import Targets, load_targets
from scamsim.config import SimConfig
from scamsim.engine import Simulation
from scamsim.events import Claim
from scamsim.metrics import RailSink, rail_figures
from scamsim.population import AGE_BANDS, BusinessSize, Channel, age_band_of, load_metros
from scamsim.scams import TYPES
from scamsim.scams import figures as scam_figures

DAY = 86_400
OUT_FILE = Path("docs/reviews/phase2_calibration_5seeds.md")
TAIL_OUT_FILE = Path("docs/reviews/phase2_calibration_20seeds_tail.md")
# Tail-driven targets (sums or averages of dollars, decided by a few very large cases). Martins'
# rule of 2 Dec 2026, adopted after the romance miss on 5 seeds: these are judged on the average of
# 20 seeds; every other target on 5 seeds (docs/calibration.md).
_IC3 = ("investment", "bec", "tech_support", "romance", "government_impersonation", "job")
TAIL_DRIVEN: tuple[str, ...] = (
    *(f"ic3_average_loss_{s}" for s in _IC3),
    *(f"ic3_loss_share_{s}" for s in _IC3),
    "ic3_60plus_share_of_losses",
    "ic3_60plus_share_lost_over_100k",
    "ftc_business_to_government_impersonation_ratio",
    "ftc_bank_impersonation_largest_business_share",
    "frps_average_ach",
    "frps_average_check",
)
SEEDS_FOR_TAIL, SEEDS_FOR_REST = 20, 5
# Not figures of the simulation: "other scam" is not a simulated type; the review targets describe
# the fraud team (Phase 5), used by the mule-detection scoring.
NOT_SIMULATED = {
    "median_reporting_delay_days_other_scam",
    "review_accounts_per_day",
    "review_confirms_true_mule_rate",
    "review_wrong_freeze_rate",
}

# Where CI checks each target's settings (fixed large sample) or structure (small dev run).
CI_CHECKS: dict[str, str] = {
    "ic3_": "scamsim/tests/test_scams.py::test_the_settings_meet_every_scam_target (large sample)",
    "ftc_": "scamsim/tests/test_scams.py::test_the_settings_meet_every_scam_target (large sample)",
    "annual_scam_victim_rate": "scamsim/tests/test_scams.py (large sample)",
    "frps_": "scamsim/tests/test_behaviour.py::test_the_dev_month_matches_every_federal_reserve_rail_target",
    "rtp_": "scamsim/tests/test_behaviour.py::test_the_dev_month_matches_every_federal_reserve_rail_target",
    "census_": "scamsim/tests/test_population.py (dev and full-size population)",
    "customer_young_account_share": "scamsim/tests/test_population.py",
    "digital_primary_share": "scamsim/tests/test_population.py",
    "business_share_under_5_staff": "scamsim/tests/test_population.py",
    "mule_": "scamsim/tests/test_mules.py (settings) and test_calibrate.py (hold times, large sample)",
    "scam_reporting_rate_to_bank": "scamsim/tests/test_calibrate.py (large sample)",
    "median_reporting_delay_days_": "scamsim/tests/test_calibrate.py and test_reactions_labels.py (large sample)",
    "reporting_delay_spread": "scamsim/tests/test_calibrate.py (large sample)",
    "mislabelled_as_unauthorised_rate": "scamsim/tests/test_calibrate.py (large sample)",
    "stolen_card_victims_per_year": "scamsim/tests/test_calibrate.py (settings)",
    "account_takeover_victims_per_year": "scamsim/tests/test_calibrate.py (settings)",
    "wrong_disputes_per_year": "scamsim/tests/test_calibrate.py (settings)",
    "session_": "scamsim/tests/test_session.py (settings, large sample)",
    "genuine_first_payee_added": "scamsim/tests/test_payee_setup.py (settings and a dev run, structure only)",
    "genuine_first_": "scamsim/tests/test_new_payees.py (settings and a dev run, structure only)",
    "scam_first_payee": "scamsim/tests/test_payee_setup.py (settings and a dev run, structure only)",
    "review_": "models/mule/tests (the review queue uses these values; not simulated)",
}


def ci_check_for(target_id: str) -> str | None:
    for prefix, where in CI_CHECKS.items():
        if target_id.startswith(prefix):
            return where
    return None


class SessionSink:
    """Session signals on online payments, by who made them (truth side, for calibration)."""

    GROUPS = ("genuine", "coached", "scam_other", "tech_support", "scam_all")

    def __init__(self, sim: Simulation) -> None:
        self.sim = sim
        self.flags: dict[str, list[npt.NDArray[np.int8]]] = {g: [] for g in self.GROUPS}
        self.remote: dict[str, list[npt.NDArray[np.int8]]] = {g: [] for g in self.GROUPS}
        self.pasted: dict[str, list[npt.NDArray[np.int8]]] = {g: [] for g in self.GROUPS}
        self.confirm: dict[str, list[npt.NDArray[np.int16]]] = {g: [] for g in self.GROUPS}
        self._case_of: dict[int, int] | None = None
        # Per scam payment: type index, on_call, remote_access, pasted, confirm_s (for reviews).
        self.scam_rows: list[npt.NDArray[np.int64]] = []

    def _add(self, group: str, e: Any, rows: npt.NDArray[np.intp]) -> None:
        if len(rows):
            self.flags[group].append(e.on_call[rows])
            self.remote[group].append(e.remote_access[rows])
            self.pasted[group].append(e.pasted[rows])
            self.confirm[group].append(e.confirm_s[rows])

    def write_day(self, r: Any) -> None:
        from scamsim.session import has_session

        e = r.events
        eligible = has_session(e, self.sim.world)
        if not eligible.any():
            return
        source = np.array(r.plugins)[r.source]
        genuine = eligible & np.isin(source, ["customers", "businesses"])
        self._add("genuine", e, np.flatnonzero(genuine))
        scam = np.flatnonzero(eligible & (source == "scammers"))
        if len(scam):
            sc: Any = next(p for p in self.sim.plugins if p.name == "scammers")
            if self._case_of is None:
                self._case_of = {int(v): k for k, v in enumerate(sc.plan.cases.victim.tolist())}
            cases = np.array([self._case_of.get(int(a), -1) for a in e.account_id[scam]])
            known = cases >= 0
            scam, cases = scam[known], cases[known]
            tech = sc.plan.cases.type[cases] == TYPES.index(
                next(t for t in TYPES if t.id == "tech_support")
            )
            coached = sc.coached[cases]
            self._add("scam_all", e, scam)
            self._add("coached", e, scam[coached])
            self._add("scam_other", e, scam[~coached])
            self._add("tech_support", e, scam[tech])
            self.scam_rows.append(
                np.column_stack(
                    [
                        sc.plan.cases.type[cases],
                        e.on_call[scam],
                        e.remote_access[scam],
                        e.pasted[scam],
                        e.confirm_s[scam],
                    ]
                ).astype(np.int64)
            )

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass

    def figures(self) -> dict[str, float]:
        def mean(parts: list[Any]) -> float:
            return float(np.concatenate(parts).mean()) if parts else float("nan")

        def median(parts: list[Any]) -> float:
            return float(np.median(np.concatenate(parts))) if parts else float("nan")

        g = "genuine"
        not_tech = "scam_all"
        return {
            "session_on_call_genuine": mean(self.flags[g]),
            "session_on_call_scam_coached": mean(self.flags["coached"]),
            "session_on_call_scam_other": mean(self.flags["scam_other"]),
            "session_remote_access_genuine": mean(self.remote[g]),
            "session_remote_access_tech_support": mean(self.remote["tech_support"]),
            "session_remote_access_scam_other": _non_tech_remote(self, not_tech),
            "session_confirm_median_seconds_genuine": median(self.confirm[g]),
            "session_confirm_median_seconds_scam": median(self.confirm["scam_all"]),
            "session_payee_pasted_genuine": mean(self.pasted[g]),
            "session_payee_pasted_scam": mean(self.pasted["scam_all"]),
        }


def _non_tech_remote(sink: SessionSink, group: str) -> float:
    """Remote access among scam payments other than tech support (all minus tech support)."""
    all_r = np.concatenate(sink.remote[group]) if sink.remote[group] else np.empty(0)
    tech = (
        np.concatenate(sink.remote["tech_support"]) if sink.remote["tech_support"] else np.empty(0)
    )
    n = len(all_r) - len(tech)
    return float((all_r.sum() - tech.sum()) / n) if n > 0 else float("nan")


class NewPayeeSink:
    """Personal customers' genuine first payments to a payee (Phase 2 correction, 7 Dec 2026).

    - `genuine_first_payee_elsewhere_low_fan_in_share`: of first payments to a person at another
      bank, the share whose payee had 2 or fewer distinct earlier payers among this bank's accounts;
    - `genuine_first_payment_2k_fast_share`: of first payments of $2,000+, the share sent by wire or
      an instant rail (P2P, RTP, FedNow).

    "Earlier payers" counts every non-card payment by the bank's own accounts (customers and
    businesses), as the bank sees them. The first `warm_up` days are skipped: at the start of a run
    every payment is a "first" one, which a real bank with years of history would not see.
    """

    BITS = 24  # dense account numbers fit in 24 bits (16.7 million accounts)

    def __init__(self, sim: Simulation, warm_up: int = 60) -> None:
        self.sim, self.warm_up = sim, warm_up
        self.pairs = np.empty(0, dtype=np.int64)  # payee * 2^BITS + payer, sorted
        self._ids = np.empty(0, dtype=np.int64)
        self.elsewhere = self.low_fan_in = self.big = self.big_fast = 0

    def _dense(self, ids: npt.NDArray[np.int64]) -> npt.NDArray[np.int64]:
        accounts = self.sim.world.accounts
        if len(self._ids) != len(accounts):  # accounts opened since the last look
            self._ids = accounts.ids()
        return np.searchsorted(self._ids, ids).astype(np.int64)

    def write_day(self, r: Any) -> None:
        from scamsim.events import EventType, Rail
        from scamsim.world import AccountKind

        e = r.events
        accounts = self.sim.world.accounts
        pay = np.flatnonzero(
            (e.event_type == EventType.PAYMENT) & ~np.isin(e.rail, [Rail.CARD, Rail.CREDIT_CARD])
        )
        if not len(pay):
            return
        ours = np.isin(
            accounts.kind(e.account_id[pay]), [AccountKind.CUSTOMER, AccountKind.BUSINESS]
        )
        rows = pay[ours]
        rows = rows[np.argsort(e.ts[rows], kind="stable")]
        payee_d, payer_d = self._dense(e.counterparty_id[rows]), self._dense(e.account_id[rows])
        key = (payee_d << self.BITS) + payer_d
        uniq, first = np.unique(key, return_index=True)
        pos = np.searchsorted(self.pairs, uniq)
        if len(self.pairs):
            seen = (pos < len(self.pairs)) & (
                self.pairs[np.minimum(pos, len(self.pairs) - 1)] == uniq
            )
        else:
            seen = np.zeros(len(uniq), dtype=bool)
        new_keys, new_rows = uniq[~seen], rows[first[~seen]]  # today's first payments, in key order
        if r.day >= self.warm_up and len(new_rows):
            genuine = np.array(r.plugins)[r.source[new_rows]] == "customers"
            payee = e.counterparty_id[new_rows]
            # Earlier distinct payers of each payee: pairs already seen for it (before today).
            p = new_keys >> self.BITS
            fan = np.searchsorted(self.pairs, (p + 1) << self.BITS) - np.searchsorted(
                self.pairs, p << self.BITS
            )
            m = genuine & (accounts.kind(payee) == AccountKind.PERSON_ELSEWHERE)
            self.elsewhere += int(m.sum())
            self.low_fan_in += int((m & (fan <= 2)).sum())
            big = genuine & (e.amount_cents[new_rows] >= 200_000)
            fast = np.isin(e.rail[new_rows], [Rail.WIRE, Rail.P2P, Rail.RTP, Rail.FEDNOW])
            self.big += int(big.sum())
            self.big_fast += int((big & fast).sum())
        if len(new_keys):
            self.pairs = np.insert(self.pairs, np.searchsorted(self.pairs, new_keys), new_keys)

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass

    def figures(self) -> dict[str, float]:
        return {
            "genuine_first_payee_elsewhere_low_fan_in_share": self.low_fan_in / self.elsewhere
            if self.elsewhere
            else float("nan"),
            "genuine_first_payment_2k_fast_share": self.big_fast / self.big
            if self.big
            else float("nan"),
        }


class PayeeTimingSink:
    """When payees are set up, against when they are first paid (timing fix, 11 Dec 2026).

    - `genuine_first_payee_added_over_24h_share` / `genuine_first_payee_added_7d_share`: of
      personal customers' genuine first payments to a payee they added during the run (electronic
      pushes: not checks or direct debits), the share added more than 24 hours / 7 days or more
      before; payees set up before the run are left out (they were added long ago by construction);
    - `scam_first_payee_added_over_24h_share`: of scam victims' first payments to a payee they
      added, the share added more than 24 hours before;
    - `genuine_push_without_setup` (structural check, must be 0): genuine electronic pushes by the
      bank's customers or businesses with no setup record (set up before the run, or added
      before the payment).
    The first `warm_up` days are skipped for the genuine shares, as in NewPayeeSink.
    """

    def __init__(self, sim: Simulation, warm_up: int = 60) -> None:
        self.sim, self.warm_up = sim, warm_up
        self.preset: npt.NDArray[np.int64] | None = None
        self.add_keys = np.empty(0, dtype=np.int64)  # sorted pair keys: earliest add per pair
        self.add_ts = np.empty(0, dtype=np.int64)
        self.paid = np.empty(0, dtype=np.int64)  # pairs paid before (non-card)
        self.genuine = self.over_24h = self.over_7d = 0
        self.scam = self.scam_over_24h = 0
        self.without_setup = 0
        self.pushes = 0

    def _lookup(self, keys: npt.NDArray[np.int64], table: npt.NDArray[np.int64]) -> Any:
        if len(table) == 0:
            return np.zeros(len(keys), dtype=bool), np.zeros(len(keys), dtype=np.int64)
        pos = np.minimum(np.searchsorted(table, keys), len(table) - 1)
        return table[pos] == keys, pos

    def write_day(self, r: Any) -> None:
        from scamsim.events import EventType, Rail
        from scamsim.payees import needs_setup, pair_keys
        from scamsim.world import AccountKind

        acc = self.sim.world.accounts
        if self.preset is None:
            tables: list[Any] = [self.sim.world.table(n) for n in ("customers", "businesses")]
            parts = [
                pair_keys(acc, t.preset_payer, t.preset_payee)
                for t in tables
                if t is not None and hasattr(t, "preset_payer")
            ]
            self.preset = np.unique(np.concatenate(parts)) if parts else np.empty(0, np.int64)
        e = r.events
        # Today's adds first (earliest add per pair is kept), so same-day adds are seen.
        add = np.flatnonzero(e.event_type == EventType.NEW_PAYEE)
        if len(add):
            k = pair_keys(acc, e.account_id[add], e.counterparty_id[add])
            order = np.lexsort((e.ts[add], k))
            k, ts = k[order], e.ts[add][order]
            k, first = np.unique(k, return_index=True)
            ts = ts[first]
            known, _ = self._lookup(k, self.add_keys)
            k, ts = k[~known], ts[~known]
            if len(k):
                keys = np.concatenate([self.add_keys, k])
                o = np.argsort(keys, kind="stable")
                self.add_keys, self.add_ts = keys[o], np.concatenate([self.add_ts, ts])[o]
        pay = np.flatnonzero(
            (e.event_type == EventType.PAYMENT) & ~np.isin(e.rail, [Rail.CARD, Rail.CREDIT_CARD])
        )
        if not len(pay):
            return
        pay = pay[np.argsort(e.ts[pay], kind="stable")]
        names = np.array(r.plugins)[r.source[pay]]
        ours = np.isin(acc.kind(e.account_id[pay]), [AccountKind.CUSTOMER, AccountKind.BUSINESS])
        keys = pair_keys(acc, e.account_id[pay], e.counterparty_id[pay])
        has_add, pos = self._lookup(keys, self.add_keys)
        add_ts = np.where(has_add, self.add_ts[pos] if len(self.add_ts) else 0, -1)
        before = has_add & (add_ts < e.ts[pay])
        preset, _ = self._lookup(keys, self.preset)
        push = needs_setup(acc, e.event_type[pay], e.rail[pay], e.counterparty_id[pay])
        genuine = np.isin(names, ["customers", "businesses"]) & ours & push
        self.pushes += int(genuine.sum())
        self.without_setup += int((genuine & ~before & ~preset).sum())
        # First payments: pairs not paid before (earlier days or earlier today).
        uniq, first = np.unique(keys, return_index=True)
        seen, _ = self._lookup(uniq, self.paid)
        is_first = np.zeros(len(pay), dtype=bool)
        is_first[first[~seen]] = True
        gap = e.ts[pay] - add_ts
        g = is_first & before & push & (names == "customers") & ~preset
        if r.day >= self.warm_up:
            self.genuine += int(g.sum())
            self.over_24h += int((g & (gap > 86_400)).sum())
            self.over_7d += int((g & (gap >= 7 * 86_400)).sum())
        sc = is_first & before & (names == "scammers")
        self.scam += int(sc.sum())
        self.scam_over_24h += int((sc & (gap > 86_400)).sum())
        if (~seen).any():
            self.paid = np.union1d(self.paid, uniq[~seen])

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass

    def figures(self) -> dict[str, float]:
        def share(a: int, b: int) -> float:
            return a / b if b else float("nan")

        return {
            "genuine_first_payee_added_over_24h_share": share(self.over_24h, self.genuine),
            "genuine_first_payee_added_7d_share": share(self.over_7d, self.genuine),
            "scam_first_payee_added_over_24h_share": share(self.scam_over_24h, self.scam),
        }


class DisputeSink:
    """Counts genuine customers' wrong disputes (reports made by the customers plug-in)."""

    def __init__(self) -> None:
        self.disputes = 0

    def write_day(self, r: Any) -> None:
        if "customers" in r.plugins:
            mine = r.source == r.plugins.index("customers")
            self.disputes += int((mine & (r.events.event_type == 3)).sum())

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass


@dataclass
class SeedResult:
    seed: int
    seconds: float
    figures: dict[str, float]
    ranking_ok: bool
    eligible_cases: dict[int, int]  # arm -> distinct warned scam cases
    eligible_payments: dict[int, int]


def run_seed(config: SimConfig) -> SeedResult:
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.engine import TeeSink

    started = time.perf_counter()
    sim = Simulation(config)
    rails, disputes, sessions = RailSink(), DisputeSink(), SessionSink(sim)
    payees, timing = NewPayeeSink(sim), PayeeTimingSink(sim)
    sim.run(TeeSink(rails, disputes, sessions, payees, timing))
    f, ranking_ok = figures_of(sim, rails, disputes)
    f.update(sessions.figures())
    f.update(payees.figures())
    f.update(timing.figures())
    if timing.without_setup:  # structural check: every genuine electronic push has a setup record
        raise RuntimeError(
            f"{timing.without_setup:,} genuine electronic payments have no payee setup record"
        )
    sc: Any = next(p for p in sim.plugins if p.name == "scammers")
    warned = [(k, a) for k, act, a, _ in sc.outcomes if act == Action.WARN]
    first: dict[int, int] = {}
    for k, a in warned:
        first.setdefault(k, a)
    return SeedResult(
        config.seed,
        time.perf_counter() - started,
        f,
        ranking_ok,
        dict(Counter(first.values())),
        dict(Counter(a for _, a in warned)),
    )


def figures_of(
    sim: Simulation, rails: RailSink, disputes: DisputeSink
) -> tuple[dict[str, float], bool]:
    """The run's value for every simulated target, by target id."""
    cfg, world = sim.config, sim.world
    years = cfg.days / 365.25
    by_name: dict[str, Any] = {p.name: p for p in sim.plugins}
    people: Any = world.table("customers")
    firms: Any = world.table("businesses")
    open0 = people.open_on(0)
    customer_years = float(open0.sum()) * years
    out: dict[str, float] = {}
    # Scams (planned cases of this run) and rails.
    sc = by_name["scammers"]
    sf = scam_figures(sc.plan.cases, retail_customer_years=customer_years)
    out.update(sf)
    ranking_ok = sf["bank_share_of_business_impersonation"] > sf["largest_other_brand_share"]
    out.update(rail_figures(rails))
    # Population.
    bands = age_band_of(people.age_on(0)[open0])
    for i, b in enumerate(AGE_BANDS):
        slug = b.replace("-", "_").replace("+", "plus")
        out[f"census_adult_share_{slug}"] = float(np.mean(bands == i))
    metros = load_metros()
    top10 = np.argsort(-metros.population)[:10]
    out["census_share_top10_metros"] = float(np.isin(people.metro[open0], top10).mean())
    last = cfg.days - 1
    open_last = people.open_on(last)
    out["customer_young_account_share"] = float(
        np.mean((last - people.opened_day[open_last]) < 365)
    )
    out["digital_primary_share"] = float(np.mean(people.channel[open0] == Channel.DIGITAL))
    out["business_share_under_5_staff"] = float(np.mean(firms.size == BusinessSize.MICRO))
    # Mules.
    mules = by_name["mules"]
    out.update(mules.figures((cfg.customers + cfg.businesses + len(mules.new_accounts)) * years))
    # Labels: over the scam cases where money moved.
    paid = np.array(sorted(sc.paid), dtype=np.int64)
    if len(paid):
        out["scam_reporting_rate_to_bank"] = float(np.mean(sc.will_report[paid]))
        delay = sc.report_delay / DAY
        for i, t in enumerate(TYPES):
            k = paid[sc.plan.cases.type[paid] == i]
            out[f"median_reporting_delay_days_{t.id}"] = (
                float(np.median(delay[k])) if len(k) else float("nan")
            )
        logs = np.log(delay[paid])
        types = sc.plan.cases.type[paid]
        centred = logs - np.array([np.median(logs[types == t]) for t in types])
        out["reporting_delay_spread"] = float(np.std(centred))
        reported = paid[sc.will_report[paid]]
        out["mislabelled_as_unauthorised_rate"] = float(
            np.mean(sc.claim[reported] == Claim.UNAUTHORISED)
        )
    fr = by_name["fraudsters"]
    out["median_reporting_delay_days_unauthorised_fraud"] = float(
        np.median(fr.report_delay[fr.will_report] / DAY)
    )
    digital_years = float((open0 & (people.channel == Channel.DIGITAL)).sum()) * years
    out["stolen_card_victims_per_year"] = float((fr.kind == 0).sum()) / customer_years
    out["account_takeover_victims_per_year"] = float((fr.kind == 1).sum()) / max(1.0, digital_years)
    out["wrong_disputes_per_year"] = disputes.disputes / customer_years
    return out, ranking_ok


def report(
    config: SimConfig, results: list[SeedResult], targets: Targets, tail_only: bool = False
) -> list[str]:
    seeds = [r.seed for r in results]
    flags = " --tail-only" if tail_only else ""
    title = "tail-driven targets on 20 seeds" if tail_only else "calibration across seeds"
    lines = [
        f"# Phase 2 step 8: {title}",
        "",
        f"`uv run python -m scamsim.calibrate --size {config.name} --seeds {len(results)}{flags}`: "
        f"{config.months} months, {config.customers:,} customers, seeds {seeds}.",
        "All figures come from the **calibrated simulation**. Each target is judged by the **average**",
        "across seeds (Martins' rule, 1 Dec 2026; tail-driven targets on 20 seeds, rule of 2 Dec 2026);",
        "the min-max across seeds is shown as a range.",
        "Tolerances are the approved ones, never widened. Run time per seed: "
        + ", ".join(f"{r.seconds / 60:.1f} min" for r in results)
        + ".",
        "",
        "| target | kind | target value | tolerance | average | min - max | judged |",
        "|---|---|---|---|---|---|---|",
    ]
    ok = out_ = 0
    for t in targets.targets:
        if tail_only and t.id not in TAIL_DRIVEN:
            continue
        if t.kind == "ranking":
            passed = sum(r.ranking_ok for r in results)
            judged = "OK" if passed == len(results) else f"OUT ({passed}/{len(results)} seeds)"
            ok += judged == "OK"
            out_ += judged != "OK"
            lines.append(f"| {t.id} | ranking | bank first | | | | {judged} |")
            continue
        if t.id in NOT_SIMULATED:
            lines.append(f"| {t.id} | {t.kind} | {t.value:g} | | | | not simulated |")
            continue
        vals = np.array([r.figures.get(t.id, float("nan")) for r in results], dtype=float)
        assert t.value is not None  # noqa: S101
        assert t.tolerance is not None  # noqa: S101
        seen = vals[np.isfinite(vals)]  # a tiny run may have nothing to measure for a target
        mean = float(seen.mean()) if len(seen) else float("nan")
        low, high = (float(seen.min()), float(seen.max())) if len(seen) else (mean, mean)
        good = t.tolerance.low <= mean <= t.tolerance.high
        ok += good
        out_ += not good
        lines.append(
            f"| {t.id} | {t.kind} | {t.value:g} | {t.tolerance.low:g} - {t.tolerance.high:g} | "
            f"{mean:.4g} | {low:.4g} - {high:.4g} | {'OK' if good else 'OUT'} |"
        )
    lines[3:3] = [
        f"**Result: {ok} of {ok + out_} simulated targets within tolerance on the average.**",
        "",
    ]
    lines += [
        "",
        "## Warning experiment: eligible scam cases per arm (Phase 4 sample size)",
        "",
        "Stand-in policy: warn on a first payment of $1,000-$9,999 to a new payee on a final rail.",
        "Arms here come from the stand-in hash; Phase 4 assigns them evenly within strata (decided).",
        "Need: about 275 scam cases per arm.",
        "",
        "| seed | arm A | arm B | arm C | smallest arm | total cases | warned payments |",
        "|---|---|---|---|---|---|---|",
    ]
    smallest = []
    for r in results:
        arms = [r.eligible_cases.get(a, 0) for a in (0, 1, 2)]
        smallest.append(min(arms))
        lines.append(
            f"| {r.seed} | {arms[0]:,} | {arms[1]:,} | {arms[2]:,} | {min(arms):,} | {sum(arms):,} | "
            f"{sum(r.eligible_payments.values()):,} |"
        )
    lines += [
        "",
        f"Smallest arm across seeds: {min(smallest):,} - {max(smallest):,} cases (need about 275).",
    ]
    return lines


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Run several seeds and write the calibration report."""
    from scamsim.config import load_config
    from scamsim.schedule_guard import QuietWindowError, ensure_not_quiet

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int)
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--tail-only", action="store_true", help="judge only tail-driven targets")
    parser.add_argument(
        "--on-pc",
        action="store_true",
        help="running on Martins' PC (never the VM or Databricks): quiet windows do not apply",
    )
    args = parser.parse_args(argv)
    out = args.out or (TAIL_OUT_FILE if args.tail_only else OUT_FILE)
    config = load_config(args.size)
    if args.months:
        config = replace(config, months=args.months)
    results: list[SeedResult] = []
    for i in range(args.seeds):
        try:  # checked before every seed, so a long job stops when a quiet window begins
            if not args.on_pc:  # the windows protect the shared VM and Databricks, not the PC
                ensure_not_quiet(f"calibration run ({config.name}, seed {config.seed + i})", now)
        except QuietWindowError as skipped:
            print(skipped)
            break
        r = run_seed(replace(config, seed=config.seed + i))
        print(f"seed {r.seed}: {r.seconds / 60:.1f} min; eligible cases per arm {r.eligible_cases}")
        results.append(r)
    if not results:
        return 0
    lines = report(config, results, load_targets(), tail_only=args.tail_only)
    if len(results) < args.seeds:
        lines.insert(
            2, f"**Partial: {len(results)} of {args.seeds} seeds (a quiet window began).**\n"
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[3])
    print(f"Wrote {out.as_posix()}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
