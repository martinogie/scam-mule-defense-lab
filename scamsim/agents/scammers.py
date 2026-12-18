"""The scammers plug-in (prefix S): scammer gangs and their victims' payments (Phase 2 step 4).

In `link` (when every customer and business exists) it plans all of the run's scam cases
(scamsim.scam_plan): victims, contact days, grooming, payments. It also opens the gangs'
receiving accounts at other banks. Then, at every intra-day step, it sends the events due in
that hour: new payees, payments, and job scams' fake checks.

Rare agents with memory (ADR 0007): each case is one victim and one gang, and the plan is its
memory. The events are sent in bulk from the time-ordered schedule, instead of asking every case
every hour, which keeps the 24 steps a day cheap.

Reactions (step 6): a warned victim may stop (and either realise, ending the case, or be talked
round and try again later); a bank call may uncover the scam; after a block the scammer adapts (a
new payee, smaller payments, maybe another rail), giving up after a second block. How likely each is
comes from the hidden truth (scamsim.truth). About half of victims report, after a delay that
depends on the scam type; some describe it as unauthorised fraud.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from scamsim.bank import Action
from scamsim.behaviour import business_hours, waking
from scamsim.calibration import load_targets
from scamsim.events import Claim, EventBatch, EventType, Rail
from scamsim.mules import SETTINGS as MULE_SETTINGS
from scamsim.mules import Roster
from scamsim.plugins import DayContext, Plugin, PluginError, SetupContext, StepContext, register
from scamsim.population import Businesses, Customers
from scamsim.rails import RULES
from scamsim.randomness import stream
from scamsim.scam_groups import GROUP_OF_TYPE, reported_types
from scamsim.scam_plan import ACCOUNTS_PER_GANG, Plan, plan
from scamsim.scams import TYPE_IDS, TYPES
from scamsim.session import SETTINGS as SESSION
from scamsim.session import Profile, session_rng, with_sessions
from scamsim.truth import load_effects
from scamsim.world import AccountKind

HOUR, DAY = 3600, 86_400
RESERVE_PER_GANG = 8  # fresh receiving accounts a gang can switch to after a block


@dataclass
class ScamBook:
    """The scam plan, published for other plug-ins to read during the run."""

    plan: Plan | None = None


def target(target_id: str) -> float:
    value = load_targets().get(target_id).value
    assert value is not None  # noqa: S101 - approved numeric assumptions
    return value


def report_delays(
    types: npt.NDArray[np.integer], rng: np.random.Generator
) -> npt.NDArray[np.int64]:
    """Seconds from a scam payment to the victim telling the bank, per case (if they ever do).

    Log-normal: the median is the approved per-type assumption, the spread `reporting_delay_spread`.
    """
    spread = target("reporting_delay_spread")
    medians = np.array([target(f"median_reporting_delay_days_{t.id}") for t in TYPES])
    median = medians[np.asarray(types, dtype=np.int64)]
    return (median * np.exp(spread * rng.standard_normal(len(median))) * DAY).astype(np.int64)


def victim_rate() -> float:
    return target("annual_scam_victim_rate")


@register
class ScammersPlugin(Plugin):
    name = "scammers"
    prefix = "S"

    def setup(self, ctx: SetupContext) -> None:
        # Published now, filled in `link`; the mules plug-in reads it from the run phase on (to find
        # job-scam victims to recruit), when every plug-in's link is finished.
        self.book = ScamBook()
        ctx.world.publish(self.name, self.book)

    def link(self, ctx: SetupContext) -> None:
        people = ctx.world.table("customers")
        firms = ctx.world.table("businesses")
        if not isinstance(people, Customers):
            raise PluginError("the scammers plug-in needs the customers plug-in (its victims)")
        cfg = ctx.world.config

        def open_accounts(count: int) -> np.ndarray:
            # Receiving accounts at other banks, many of them opened recently (young accounts).
            opened = -ctx.rng.integers(5, 900, size=count)
            return ctx.world.accounts.open(count, AccountKind.EXTERNAL, opened, self.name)

        self.plan: Plan = plan(
            people,
            firms if isinstance(firms, Businesses) else None,
            cfg.days,
            cfg.start_date,
            victim_rate(),
            ctx.rng,
            open_accounts,
            roster if isinstance(roster := ctx.world.table("mules"), Roster) else None,
            MULE_SETTINGS.own_victim_share,
        )
        self.book.plan = self.plan
        # Each gang keeps a reserve of fresh receiving accounts for when one gets blocked.
        gangs = len(self.plan.gang_accounts) // ACCOUNTS_PER_GANG
        self.reserve = open_accounts(gangs * RESERVE_PER_GANG)
        self.reserve_used = np.zeros(gangs, dtype=np.int64)
        self._prepare_reactions(ctx)

    def _prepare_reactions(self, ctx: SetupContext) -> None:
        """Per case: coached by phone? will the victim report, after how long, and how?"""
        c, rng, truth = self.plan.cases, ctx.rng, load_effects()
        n = len(c)
        self.truth = truth
        coachable = np.isin([TYPES[int(t)].id for t in c.type], truth.coached_types)
        self.coached = coachable & (rng.random(n) < truth.share_of_cases_coached)
        self.will_report = rng.random(n) < target("scam_reporting_rate_to_bank")
        self.report_delay = report_delays(c.type, rng)
        unauthorised = rng.random(n) < target("mislabelled_as_unauthorised_rate")
        self.claim = np.where(unauthorised, int(Claim.UNAUTHORISED), int(Claim.SCAM))
        # The scam type each victim will name when reporting (sometimes wrong). Own random stream,
        # so no other draw in the run changes (Phase 4 step 1).
        own = stream(ctx.world.config.seed, "reported_type", self.name)
        named = reported_types(c.type, truth.wrong_reported_type_rate, own)
        self.reported_type = np.where(self.claim == int(Claim.SCAM), named, -1).astype(np.int8)
        self.stopped = np.zeros(n, dtype=bool)
        self.blocks = np.zeros(n, dtype=np.int64)
        self.extra: list[
            tuple[int, int, int, int, int, int, int]
        ] = []  # ts, kind, payer, payee, cents, rail, case
        self.paid: dict[
            int, list[tuple[int, int, int]]
        ] = {}  # case -> (payee, cents, rail) that went ahead
        self.report_due: dict[int, int] = {}
        self.reported: set[int] = set()
        self.outcomes: list[
            tuple[int, int, int, str]
        ] = []  # case, action, arm, outcome (truth log)
        self.outcome_ts: list[int] = []  # when each outcome's payment was attempted (same order)
        self.adaptations: list[
            tuple[int, int, int, int, int, int]
        ] = []  # case, ts, old payee, new payee, parts, rail
        self._last_case = np.empty(0, dtype=np.int64)
        self._last_rows: list[
            tuple[int, int, int, int, int, int]
        ] = []  # row, case, payee, cents, rail, ts
        self._rejected: set[int] = set()

    def _commit_last(self) -> None:
        """Payments from the previous step that the bank didn't stop now count as paid."""
        for row, case, payee, cents, rail, ts in self._last_rows:
            if row in self._rejected:
                continue
            self.paid.setdefault(case, []).append((payee, cents, rail))
            if self.will_report[case] and case not in self.reported:
                self.report_due[case] = ts + int(self.report_delay[case])
        self._last_rows, self._rejected = [], set()

    def step_at(self, ctx: StepContext) -> EventBatch:
        self._commit_last()
        sch, c = self.plan.schedule, self.plan.cases
        lo, hi = np.searchsorted(sch.ts, [ctx.start, ctx.end])
        rows = [r for r in range(lo, hi) if not self.stopped[sch.case[r]]]
        events = [
            (
                int(sch.ts[r]),
                int(sch.kind[r]),
                int(sch.payer[r]),
                int(sch.payee[r]),
                int(sch.cents[r]),
                int(sch.rail[r]),
                int(sch.case[r]),
                -1,
            )
            for r in rows
        ]
        due_extra = [
            x for x in self.extra if ctx.start <= x[0] < ctx.end and not self.stopped[x[6]]
        ]
        self.extra = [x for x in self.extra if x[0] >= ctx.end]
        events += [(*x, -1) for x in due_extra]
        # A retry or a post-block payment can fall after the victim (or the receiving account) has
        # gone; it doesn't happen. Planned rows are already cut at the victim's account close.
        if events:
            ids = np.array([(e[2], e[3]) for e in events], dtype=np.int64)
            moving = np.isin(
                [e[1] for e in events], [int(EventType.PAYMENT), int(EventType.NEW_PAYEE)]
            )
            accounts = ctx.world.accounts
            ok = ~moving | (
                accounts.is_open(ids[:, 0], ctx.day) & accounts.is_open(ids[:, 1], ctx.day)
            )
            events = [e for e, keep in zip(events, ok.tolist(), strict=True) if keep]
        # Reports due this step: the victim tells the bank about each payment that went ahead.
        open_now = ctx.world.accounts
        for case, when in list(self.report_due.items()):
            if ctx.start <= when < ctx.end and case not in self.reported:
                self.reported.add(case)
                self.stopped[case] = True  # once reported, the victim stops paying
                victim = int(c.victim[case])
                if not open_now.is_open(np.array([victim]), ctx.day)[0]:
                    continue
                for payee, cents, rail in self.paid.get(case, []):
                    events.append(
                        (
                            when,
                            int(EventType.REPORT),
                            victim,
                            payee,
                            cents,
                            rail,
                            case,
                            int(self.claim[case]),
                        )
                    )
            if case in self.reported:
                self.report_due.pop(case, None)
        if not events:
            self._last_case = np.empty(0, dtype=np.int64)
            return EventBatch.empty()
        cols = np.array(events, dtype=np.int64)
        self._last_case = cols[:, 6]
        for i, (ts, kind, payer, payee, cents, rail, case, _) in enumerate(events):
            if kind == EventType.PAYMENT and payer == int(c.victim[case]):
                self._last_rows.append((i, case, payee, cents, rail, ts))
        batch = EventBatch.of(
            ts=cols[:, 0],
            event_type=cols[:, 1],
            account_id=cols[:, 2],
            counterparty_id=cols[:, 3],
            amount_cents=cols[:, 4],
            rail=cols[:, 5],
            claim=cols[:, 7],
            reported_type=np.where(
                (cols[:, 1] == int(EventType.REPORT)) & (cols[:, 7] == int(Claim.SCAM)),
                self.reported_type[np.maximum(cols[:, 6], 0)],
                -1,
            ),
        )
        return with_sessions(
            batch, ctx.world, session_rng(ctx, self.name), self._session(cols[:, 6])
        )

    def _session(self, cases: npt.NDArray[np.int64]) -> Profile:
        """Coached victims are on the phone; tech-support victims often let the scammer in."""
        s, c = SESSION, self.plan.cases
        tech = TYPE_IDS.index("tech_support")
        return Profile(
            on_call=np.where(self.coached[cases], s.on_call_coached, s.on_call_scam),
            remote_access=np.where(c.type[cases] == tech, s.remote_tech_support, s.remote_scam),
            confirm_median_s=s.confirm_scam_s,
            pasted=s.pasted_scam,
        )

    def react(
        self,
        ctx: DayContext | StepContext,
        rows: npt.NDArray[np.int64],
        action: npt.NDArray[np.int8],
        arm: npt.NDArray[np.int8],
        group: npt.NDArray[np.int8] | None = None,
    ) -> npt.NDArray[np.bool_]:
        """Victims react to the bank (hidden truth decides how); blocked scammers adapt."""
        c, truth, rng = self.plan.cases, self.truth, ctx.rng
        go = np.ones(len(rows), dtype=bool)
        for j, row in enumerate(rows.tolist()):
            k = int(self._last_case[row])
            act, a = int(action[j]), int(arm[j])
            type_id = TYPES[int(c.type[k])].id
            # A scam-specific warning only fits if the bank guessed the right scam group.
            matched = group is None or int(group[j]) == GROUP_OF_TYPE[type_id]
            payment = next((x for x in self._last_rows if x[0] == row), None)
            if payment is None:
                go[j] = act != Action.BLOCK
                continue
            _, _, payee, cents, rail, ts = payment
            if act == Action.WARN:
                if rng.random() < truth.stop_chance(
                    a, type_id, bool(self.coached[k]), int(c.band[k]), matched
                ):
                    go[j] = False
                    if rng.random() < truth.case_ends_after_stopping:
                        self.stopped[k] = True
                        self._log(k, act, a, "stopped: realised it was a scam", ts)
                    else:
                        retry = waking(ts + int(rng.uniform(2, 48) * HOUR))
                        self.extra.append(
                            (retry, int(EventType.PAYMENT), int(c.victim[k]), payee, cents, rail, k)
                        )
                        self._log(k, act, a, "stopped, but talked round: tries again later", ts)
                else:
                    self._log(k, act, a, "went ahead despite the warning", ts)
            elif act == Action.HOLD:
                p = (
                    truth.call_uncovers_scam_if_coached
                    if self.coached[k]
                    else truth.call_uncovers_scam
                )
                if rng.random() < p:
                    go[j] = False
                    self.stopped[k] = True
                    self._log(k, act, a, "bank's call uncovered the scam", ts)
                else:
                    self._log(k, act, a, "released after the call", ts)
            else:  # BLOCK: the scammer adapts (new payee, smaller payments, maybe another rail)
                go[j] = False
                self.blocks[k] += 1
                if self.blocks[k] > 2:
                    self.stopped[k] = True
                    self._log(k, act, a, "blocked: scammer gave up", ts)
                else:
                    self._adapt(ctx, k, ts, payee, cents, rail)
                    self._log(k, act, a, "blocked: scammer adapted", ts)
            if not go[j]:
                self._rejected.add(row)
        return go

    def _log(self, k: int, act: int, arm: int, outcome: str, ts: int) -> None:
        self.outcomes.append((k, act, arm, outcome))
        self.outcome_ts.append(ts)

    def _adapt(
        self, ctx: DayContext | StepContext, k: int, ts: int, payee: int, cents: int, rail: int
    ) -> None:
        """After a block: a new payee, smaller payments, maybe another rail."""
        c, rng = self.plan.cases, ctx.rng
        earliest = getattr(ctx, "end", (ctx.day + 1) * DAY)  # from the next step on
        t = TYPES[int(c.type[k])]
        g = int(c.gang[k])
        if self.reserve_used[g] < RESERVE_PER_GANG:  # a fresh account, not yet reported
            new_payee = int(self.reserve[g * RESERVE_PER_GANG + self.reserve_used[g]])
            self.reserve_used[g] += 1
        else:
            pool = self.plan.gang_accounts[g * ACCOUNTS_PER_GANG : (g + 1) * ACCOUNTS_PER_GANG]
            choices = pool[pool != payee]
            new_payee = int(rng.choice(choices)) if len(choices) else payee
        rails = [
            int(r) for r in t.rails if int(r) != rail and r not in (Rail.CARD, Rail.CREDIT_CARD)
        ] or [rail]
        new_rail = int(rng.choice(rails))
        parts = int(rng.integers(2, 4))
        parts = max(1, min(parts, cents))  # never split into payments of no money
        when = waking(ts + int(rng.uniform(1, 24) * HOUR))
        if RULES[Rail(new_rail)].business_days_only:
            when = business_hours(when, ctx.date, ctx.day)
        victim = int(c.victim[k])
        self.extra.append(
            (max(when - 600, earliest), int(EventType.NEW_PAYEE), victim, new_payee, 0, -1, k)
        )
        for i in range(parts):
            self.extra.append(
                (
                    max(when, earliest) + i * 1800,
                    int(EventType.PAYMENT),
                    victim,
                    new_payee,
                    cents // parts,
                    new_rail,
                    k,
                )
            )
        # The case's later planned payments go to the new payee too.
        sch = self.plan.schedule
        # The gang stops using the blocked account: its later planned payments and new payees,
        # in this case and the gang's other cases, switch to the new account.
        gang_cases = np.flatnonzero(c.gang == g)
        later = np.flatnonzero(np.isin(sch.case, gang_cases) & (sch.ts > ts) & (sch.payee == payee))
        sch.payee[later] = new_payee
        self.adaptations.append((k, ts, payee, new_payee, parts, new_rail))
