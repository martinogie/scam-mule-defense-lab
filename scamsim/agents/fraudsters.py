"""The fraudsters plug-in (prefix F): unauthorised fraud, the contrast case to scams (step 6).

In a scam the genuine customer is tricked into sending money themselves (authorised). In
unauthorised fraud a criminal moves the money without the customer: stolen card details, or a
taken-over online banking login. The differences matter for detection and for refunds:

- **Stolen cards:** a burst of card payments at shops the customer has never used, over a day
  or two, often online, at any hour.
- **Account takeover:** a login from a device and address the customer has never used, a new payee,
  then fast transfers out within the hour. Each takeover pays out to its own drop account at another
  bank: criminals rotate drop accounts, so one blocked drop doesn't stop the next takeover. (Until
  Dec 2026 all takeovers shared 20 drops; the bank had blocked all 20 within about seven months, so
  later takeovers were all stopped at the first payment and none appeared in months 8-24.)
- **Labels:** the customer notices quickly (statements, alerts) and nearly always reports it,
  because unauthorised payments carry a refund right (Regulation E); the report is "unauthorised".
- **Reactions:** a warning reaches the criminal, who ignores it; a hold-and-call reaches the real
  customer, who stops it at once and reports it.

Volumes are assumptions in calibration_targets.yaml (stolen_card_victims_per_year, about 1% of
customers a year; account_takeover_victims_per_year, about 0.1%), with FTC identity theft reports
as a lower bound.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from scamsim.bank import Action
from scamsim.calibration import load_targets
from scamsim.events import Claim, EventBatch, EventType, Rail
from scamsim.identity import FRAUD_DEVICE, FRAUD_IP
from scamsim.plugins import DayContext, Plugin, PluginError, SetupContext, StepContext, register
from scamsim.population import Channel, Customers
from scamsim.session import SETTINGS as SESSION
from scamsim.session import session_rng, with_sessions
from scamsim.world import AccountKind

HOUR, DAY = 3600, 86_400
CARD, TAKEOVER = 0, 1
KIND_NAMES = ("stolen card", "account takeover")


def _target(target_id: str) -> float:
    value = load_targets().get(target_id).value
    assert value is not None  # noqa: S101 - numeric assumptions
    return value


@dataclass(frozen=True)
class FraudSettings:
    # Approved-or-proposed assumptions in calibration_targets.yaml (FTC figures are a lower bound).
    card_victims_per_year: float = field(
        default_factory=lambda: _target("stolen_card_victims_per_year")
    )
    takeover_victims_per_year: float = field(  # of customers who bank online
        default_factory=lambda: _target("account_takeover_victims_per_year")
    )
    card_payments: tuple[int, int] = (1, 6)
    card_median_cents: int = 9_000
    takeover_payments: tuple[int, int] = (1, 3)
    takeover_median_cents: int = 150_000
    report_rate: float = 0.92  # unauthorised payments are nearly always reported (refund right)
    # Each takeover's drop account was opened this many days before the case (range).
    drop_opened_days: tuple[int, int] = (30, 900)


SETTINGS = FraudSettings()


def report_delay_median_days() -> float:
    return _target("median_reporting_delay_days_unauthorised_fraud")


@register
class FraudstersPlugin(Plugin):
    name = "fraudsters"
    prefix = "F"

    def setup(self, ctx: SetupContext) -> None:
        pass  # drop accounts are opened in `link`, one per takeover case, once the cases are drawn

    def link(self, ctx: SetupContext) -> None:
        people = ctx.world.table("customers")
        if not isinstance(people, Customers):
            raise PluginError("the fraudsters plug-in needs the customers plug-in (its victims)")
        merchants = ctx.world.accounts.ids(kind=AccountKind.MERCHANT)
        if len(merchants) == 0:
            raise PluginError("the fraudsters plug-in needs the outside plug-in (shops)")
        cfg, rng, s = ctx.world.config, ctx.rng, SETTINGS
        years = cfg.days / 365.25
        open0 = np.flatnonzero(people.open_on(0) & (people.closed_day > cfg.days))
        digital = open0[people.channel[open0] == Channel.DIGITAL]
        n_card = rng.poisson(s.card_victims_per_year * len(open0) * years)
        n_take = rng.poisson(s.takeover_victims_per_year * len(digital) * years)
        victims = (
            np.concatenate([rng.choice(open0, size=n_card), rng.choice(digital, size=n_take)])
            if len(open0)
            else np.empty(0, np.int64)
        )
        kind = np.concatenate([np.full(n_card, CARD), np.full(n_take, TAKEOVER)])
        start = rng.integers(0, max(cfg.days, 1), size=len(victims))
        self.kind, self.victim = kind, people.account[victims]
        self.start_day = start
        # One fresh drop account per takeover case (-1 for stolen-card cases, which pay shops).
        takeovers = np.flatnonzero(kind == TAKEOVER)
        lo, hi = s.drop_opened_days
        opened = start[takeovers] - rng.integers(lo, hi, size=len(takeovers))
        self.drop = np.full(len(victims), -1, dtype=np.int64)
        self.drop[takeovers] = ctx.world.accounts.open(
            len(takeovers), AccountKind.EXTERNAL, opened, self.name
        )
        rows: list[
            tuple[int, int, int, int, int, int, int, int, int]
        ] = []  # ts, kind, payer, payee, cents, rail, device, ip, case
        for k in range(len(victims)):
            t0 = int(start[k]) * DAY + int(rng.integers(0, DAY))
            victim = int(self.victim[k])
            if kind[k] == CARD:
                for _ in range(int(rng.integers(s.card_payments[0], s.card_payments[1] + 1))):
                    ts = t0 + int(rng.integers(0, 2 * DAY))
                    cents = int(s.card_median_cents * rng.lognormal(0, 1.0))
                    rows.append(
                        (
                            ts,
                            int(EventType.PAYMENT),
                            victim,
                            int(rng.choice(merchants)),
                            max(100, cents),
                            int(Rail.CARD),
                            -1,
                            -1,
                            k,
                        )
                    )
            else:
                device, ip = (
                    FRAUD_DEVICE + k,
                    FRAUD_IP + int(rng.integers(0, 50)),
                )  # criminals reuse addresses
                drop = int(self.drop[k])
                rows.append((t0, int(EventType.LOGIN), victim, -1, 0, -1, device, ip, k))
                rows.append(
                    (t0 + 300, int(EventType.NEW_PAYEE), victim, drop, 0, -1, device, ip, k)
                )
                for j in range(
                    int(rng.integers(s.takeover_payments[0], s.takeover_payments[1] + 1))
                ):
                    cents = int(s.takeover_median_cents * rng.lognormal(0, 0.7))
                    rail = int(Rail.RTP) if rng.random() < 0.5 else int(Rail.P2P)
                    rows.append(
                        (
                            t0 + 600 + j * 900,
                            int(EventType.PAYMENT),
                            victim,
                            drop,
                            cents,
                            rail,
                            device,
                            ip,
                            k,
                        )
                    )
        rows.sort()
        cols = np.array(rows, dtype=np.int64).reshape(-1, 9)
        cut = cols[:, 0] < cfg.days * DAY
        self.schedule = cols[cut]
        median = report_delay_median_days()
        n = len(victims)
        self.will_report = rng.random(n) < s.report_rate
        self.report_delay = (median * np.exp(rng.standard_normal(n)) * DAY).astype(np.int64)
        self.stopped = np.zeros(n, dtype=bool)
        self.paid: dict[int, list[tuple[int, int, int]]] = {}
        self.report_due: dict[int, int] = {}
        self.reported: set[int] = set()
        self._last: list[
            tuple[int, int, int, int, int, int]
        ] = []  # row, case, payee, cents, rail, ts
        self._last_case = np.empty(0, dtype=np.int64)
        self._rejected: set[int] = set()

    def _commit_last(self) -> None:
        for row, case, payee, cents, rail, ts in self._last:
            if row in self._rejected:
                continue
            self.paid.setdefault(case, []).append((payee, cents, rail))
            if self.will_report[case] and case not in self.reported:
                self.report_due.setdefault(case, ts + int(self.report_delay[case]))
        self._last, self._rejected = [], set()

    def step_at(self, ctx: StepContext) -> EventBatch:
        self._commit_last()
        s = self.schedule
        lo, hi = np.searchsorted(s[:, 0], [ctx.start, ctx.end])
        events = [(*(int(x) for x in s[r]), -1) for r in range(lo, hi) if not self.stopped[s[r, 8]]]
        for case, when in list(self.report_due.items()):
            if ctx.start <= when < ctx.end:
                self.reported.add(case)
                self.report_due.pop(case)
                for payee, cents, rail in self.paid.get(case, []):
                    events.append(
                        (
                            when,
                            int(EventType.REPORT),
                            int(self.victim[case]),
                            payee,
                            cents,
                            rail,
                            -1,
                            -1,
                            case,
                            int(Claim.UNAUTHORISED),
                        )
                    )
        events = [e for e in events if ctx.world.accounts.is_open(np.array([e[2]]), ctx.day)[0]]
        if not events:
            self._last_case = np.empty(0, dtype=np.int64)
            return EventBatch.empty()
        cols = np.array(events, dtype=np.int64)
        self._last_case = cols[:, 8]
        for i, e in enumerate(events):
            if e[1] == EventType.PAYMENT:
                self._last.append((i, e[8], e[3], e[4], e[5], e[0]))
        batch = EventBatch.of(
            ts=cols[:, 0],
            event_type=cols[:, 1],
            account_id=cols[:, 2],
            counterparty_id=cols[:, 3],
            amount_cents=cols[:, 4],
            rail=cols[:, 5],
            device=cols[:, 6],
            ip=cols[:, 7],
            claim=cols[:, 9],
        )
        # Takeover transfers are online sessions run by the criminal (card fraud has none).
        return with_sessions(batch, ctx.world, session_rng(ctx, self.name), SESSION.criminal())

    def react(
        self,
        ctx: DayContext | StepContext,
        rows: npt.NDArray[np.int64],
        action: npt.NDArray[np.int8],
        arm: npt.NDArray[np.int8],
        group: npt.NDArray[np.int8] | None = None,
    ) -> npt.NDArray[np.bool_]:
        """A warning reaches the criminal (ignored); a call reaches the real customer (stopped)."""
        go = np.asarray(action == Action.WARN)
        for j, row in enumerate(rows.tolist()):
            if not go[j]:
                case = int(self._last_case[row])
                self._rejected.add(row)
                self.stopped[case] = True
                if action[j] == Action.HOLD:  # the real customer, now alerted, reports at once
                    self.will_report[case] = True
                    self.report_delay[case] = HOUR
        return go
