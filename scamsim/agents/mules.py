"""The mules plug-in (prefix M): this bank's money mules, receiving scam money and passing it on.

- `setup`: opens the accounts opened for muling (young, M-...) and a few cash-out accounts at other
  banks, and publishes the new accounts' roster (the scammers plug-in sends some of its own victims'
  instant payments to them).
- `link`: recruits existing customers as mules and plans the scam payments that victims at other
  banks send in.
- At the first intra-day step: recruits some of step 4's job-scam victims (read from the scammers'
  published plan, complete by then).
- Every step: sends the incoming scam payments due; sees which scam payments reached a mule in
  the previous step (ADR 0007) and schedules each one's forwarding after a holding time; sends the
  forwards that fall due. Only scam money is forwarded: a recruited customer's salary stays put.
- Every day: a few logins for the accounts opened for muling (the mule checking for money).

Model settings and targets: scamsim.mules.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from scamsim.behaviour import business_hours
from scamsim.events import Claim, EventBatch, EventType, Rail
from scamsim.identity import (
    CONTROLLER_DEVICE,
    CONTROLLER_IP,
    CONTROLLER_PHONE,
    MULE_DEVICE,
    MULE_IP,
    MULE_PHONE,
)
from scamsim.mules import (
    JOB_VICTIM,
    SETTINGS,
    Roster,
    figures,
    hold_seconds,
    inbound_schedule,
    mule_count,
    plan_new_accounts,
    recruit_customers,
    recruit_job_victims,
)
from scamsim.plugins import DayContext, Plugin, PluginError, SetupContext, StepContext, register
from scamsim.population import Customers
from scamsim.rails import RULES
from scamsim.scams import TYPE_IDS
from scamsim.session import SETTINGS as SESSION
from scamsim.session import session_rng, with_sessions
from scamsim.world import AccountKind

HOUR, DAY = 3600, 86_400
SLOW = (int(Rail.ACH), int(Rail.WIRE))


@register
class MulesPlugin(Plugin):
    name = "mules"
    prefix = "M"

    def setup(self, ctx: SetupContext) -> None:
        cfg, s = ctx.world.config, SETTINGS
        self.total = mule_count(cfg.customers + cfg.businesses, cfg.days)
        new = plan_new_accounts(self.total, cfg.days, ctx.rng)
        new.account = ctx.world.accounts.open(
            len(new), AccountKind.CUSTOMER, new.opened_day, self.name
        )
        # Networks: each controller runs several accounts. Some accounts opened for muling are
        # registered with the network's phone; the rest with their own (a straw person's).
        self.networks = max(1, round(len(new) / s.accounts_per_network))
        new.network = ctx.rng.integers(0, self.networks, size=len(new))
        own = np.arange(len(new), dtype=np.int64)
        shared = ctx.rng.random(len(new)) < s.network_phone_share
        phones = np.where(shared, CONTROLLER_PHONE + new.network, MULE_PHONE + own)
        ctx.world.accounts.set_phone(new.account, phones)
        self.own_index = {int(a): i for i, a in enumerate(new.account.tolist())}
        # Which accounts the controller runs (decided once per mule).
        run_new = ctx.rng.random(len(new)) < s.controlled_new
        self.controlled: set[int] = set(new.account[run_new].tolist())
        self.new_accounts = new
        self.roster = replace(new)  # grows in link and at the first step; `new` is never changed
        opened = -ctx.rng.integers(30, 2_000, size=s.cashout_accounts)
        self.cashout = ctx.world.accounts.open(
            s.cashout_accounts, AccountKind.EXTERNAL, opened, self.name
        )
        ctx.world.publish(self.name, new)

    def link(self, ctx: SetupContext) -> None:
        people = ctx.world.table("customers")
        if not isinstance(people, Customers):
            raise PluginError("the mules plug-in needs the customers plug-in (its recruits)")
        cfg = ctx.world.config
        self.people = people
        recruits = recruit_customers(people, self.total, cfg.days, ctx.rng)
        recruits.network = ctx.rng.integers(0, self.networks, size=len(recruits))
        run = ctx.rng.random(len(recruits)) < SETTINGS.controlled_recruited
        self.controlled |= set(recruits.account[run].tolist())
        self.roster.add(recruits)
        self.elsewhere = ctx.world.accounts.ids(kind=AccountKind.PERSON_ELSEWHERE)
        if len(self.elsewhere) == 0:
            raise PluginError(
                "the mules plug-in needs the outside plug-in (victims at other banks)"
            )
        self._set_inbound(inbound_schedule(self.roster, self.elsewhere, ctx.rng), cfg.start_date)
        self.expected: set[tuple[int, int, int, int]] = set()  # scam money due to land at a mule
        self.pending: list[
            tuple[int, int, int, int, int, int]
        ] = []  # due, payer, payee, cents, rail, arrived
        self.first_in: dict[int, int] = {}  # mule account -> first scam money in (seconds)
        self.holds: list[int] = []  # seconds from arrival to forwarding
        self.forwarded_cents = 0
        self.chained = 0
        self._job_done = False
        self.notices: list[
            tuple[int, int, int]
        ] = []  # when, mule account, amount (other banks' notices)

    def _set_inbound(self, inbound: tuple[np.ndarray, ...], start: object) -> None:
        ts, payer, payee, cents, rail = inbound
        # ACH and wires move only in business hours on business days.
        slow = np.isin(rail, SLOW)
        ts = ts.copy()
        ts[slow] = [business_hours(int(t), start, 0) for t in ts[slow]]  # type: ignore[arg-type]
        order = np.argsort(ts, kind="stable")
        self.inbound = (ts[order], payer[order], payee[order], cents[order], rail[order])

    def _recruit_job_victims(self, ctx: StepContext) -> None:
        self._job_done = True
        book = ctx.world.table("scammers")
        plan = getattr(book, "plan", None)
        if plan is None:
            return
        s, c = plan.schedule, plan.cases
        job = np.flatnonzero(c.type == TYPE_IDS.index("job"))
        pays = (s.kind == EventType.PAYMENT) & (s.payer == c.victim[s.case])
        last = np.full(len(c), -1, dtype=np.int64)
        np.maximum.at(last, s.case[pays], s.ts[pays] // DAY)
        job = job[last[job] >= 0]
        rec = recruit_job_victims(
            c.victim[job], last[job], self.people, ctx.world.config.days, ctx.rng
        )
        rec = Roster(
            *(
                getattr(rec, f)[~np.isin(rec.account, self.roster.account)]
                for f in ("account", "kind", "opened_day", "active_from", "active_to")
            )
        )
        rec.network = ctx.rng.integers(0, self.networks, size=len(rec))
        run = ctx.rng.random(len(rec)) < SETTINGS.controlled_recruited
        self.controlled |= set(rec.account[run].tolist())
        self.roster.add(rec)
        more = inbound_schedule(rec, self.elsewhere, ctx.rng)
        merged = tuple(np.concatenate([a, b]) for a, b in zip(self.inbound, more, strict=True))
        self._set_inbound(merged, ctx.world.config.start_date)
        # This bank's own victims whose scam payments go to a mule here (step 4, rerouted).
        # (Only a victim's own payment into a mule counts, never a job scam's fake check paid in.)
        to_mule = (
            (s.kind == EventType.PAYMENT)
            & (s.payer == c.victim[s.case])
            & np.isin(s.payee, self.roster.account)
        )
        for k in np.flatnonzero(to_mule):
            self.expected.add((int(s.ts[k]), int(s.payer[k]), int(s.payee[k]), int(s.cents[k])))

    def step(self, ctx: DayContext) -> EventBatch:
        """The accounts opened for muling: the mule logs in now and then to check for money."""
        r = self.new_accounts
        live = np.flatnonzero(r.opened_day <= ctx.day)
        rows = np.repeat(live, ctx.rng.poisson(0.5, size=len(live)))
        ts = ctx.day_start + ctx.rng.integers(8 * HOUR, 23 * HOUR, size=len(rows))
        # Often the controller logs in from their own device and address; otherwise the mule does.
        controlled = np.isin(r.account[rows], list(self.controlled))
        by_controller = controlled & (ctx.rng.random(len(rows)) < SETTINGS.controller_login_rate)
        net = r.network[rows]
        device = np.where(by_controller, CONTROLLER_DEVICE + net, MULE_DEVICE + rows)
        ip = np.where(by_controller, CONTROLLER_IP + net, MULE_IP + rows)
        return EventBatch.of(
            ts=ts,
            event_type=np.full(len(rows), int(EventType.LOGIN)),
            account_id=r.account[rows],
            counterparty_id=np.full(len(rows), -1),
            amount_cents=np.zeros(len(rows)),
            rail=np.full(len(rows), -1),
            device=device,
            ip=ip,
        )

    def step_at(self, ctx: StepContext) -> EventBatch:
        if not self._job_done:
            self._recruit_job_victims(ctx)
        rng, s = ctx.rng, SETTINGS
        rows: list[tuple[int, ...]] = []  # ts, kind, payer, payee, cents, rail, device, ip
        network = dict(zip(self.roster.account.tolist(), self.roster.network.tolist(), strict=True))
        # 1. Scam money that reached a mule in the previous step: plan each forward.
        arrived = ctx.payments_into(self.roster.account)
        for k in range(len(arrived)):
            key = (
                int(arrived.ts[k]),
                int(arrived.account_id[k]),
                int(arrived.counterparty_id[k]),
                int(arrived.amount_cents[k]),
            )
            if key not in self.expected:
                continue  # a recruited customer's salary or a friend's transfer: not forwarded
            self.expected.discard(key)
            when, mule, cents = key[0], key[2], key[3]
            self.first_in.setdefault(mule, when)
            keep = 1 - rng.uniform(*s.cut)
            parts = int(rng.integers(s.forward_splits[0], s.forward_splits[1] + 1))
            hold = hold_seconds(rng, parts)
            rails = np.array([int(r) for r, _ in s.forward_rails])
            p = np.array([w for _, w in s.forward_rails])
            for j in range(parts):
                rail = int(rails[rng.choice(len(rails), p=p / p.sum())])
                due = max(when + int(hold[j]), ctx.start)  # it can't move before the mule sees it
                if RULES[Rail(rail)].business_days_only:
                    due = business_hours(due, ctx.date, ctx.day)
                live = self.roster.active_at(due // DAY)
                live = live[live != mule]
                if len(live) and rng.random() < s.chain_share:
                    payee = int(rng.choice(live))
                else:
                    payee = int(rng.choice(self.cashout))
                self.pending.append((due, mule, payee, int(cents * keep / parts), rail, when))
        # 2. Scam payments from victims at other banks, due this step.
        in_ts, in_payer, in_payee, in_cents, in_rail = self.inbound
        lo, hi = np.searchsorted(in_ts, [ctx.start, ctx.end])
        for k in range(lo, hi):
            row = (int(in_ts[k]), int(in_payer[k]), int(in_payee[k]), int(in_cents[k]))
            rows.append((row[0], int(EventType.PAYMENT), *row[1:], int(in_rail[k]), -1, -1))
            self.expected.add(row)
            if rng.random() < s.other_bank_victim_reports:  # that victim tells their own bank
                delay = s.other_bank_victim_delay_days * np.exp(
                    rng.standard_normal()
                ) + rng.integers(*s.notice_lag_days)
                self.notices.append((row[0] + int(delay * DAY), row[2], row[3]))
        # Notices from other banks falling due this step (if the account is still open).
        due_notices = [n for n in self.notices if ctx.start <= n[0] < ctx.end]
        self.notices = [n for n in self.notices if n[0] >= ctx.end]
        for when, mule, cents in due_notices:
            if ctx.world.accounts.is_open(np.array([mule]), ctx.day)[0]:
                rows.append(
                    (
                        when,
                        int(EventType.BANK_NOTICE),
                        mule,
                        -1,
                        cents,
                        -1,
                        -1,
                        -1,
                        int(Claim.RECEIVED_FRAUD),
                    )
                )
        # 3. Forwards due this step (from mules still open; a closed recruit's money is stuck).
        due_now = [p for p in self.pending if p[0] < ctx.end]
        self.pending = [p for p in self.pending if p[0] >= ctx.end]
        accounts = ctx.world.accounts
        for due, mule, to, amount, r, when in due_now:
            if amount <= 0 or not accounts.is_open(np.array([mule]), ctx.day)[0]:
                continue
            if not accounts.is_open(np.array([to]), ctx.day)[0]:
                to = int(rng.choice(self.cashout))
            ts = max(due, ctx.start)
            # Before moving money the account is logged in to, often by the controller.
            is_new = mule in self.own_index
            if mule in self.controlled and rng.random() < s.controller_login_rate:
                net = network[mule]
                rows.append(
                    (
                        max(ts - 120, ctx.start),
                        int(EventType.LOGIN),
                        mule,
                        -1,
                        0,
                        -1,
                        CONTROLLER_DEVICE + net,
                        CONTROLLER_IP + net,
                    )
                )
            elif is_new:
                i = self.own_index[mule]
                rows.append(
                    (
                        max(ts - 120, ctx.start),
                        int(EventType.LOGIN),
                        mule,
                        -1,
                        0,
                        -1,
                        MULE_DEVICE + i,
                        MULE_IP + i,
                    )
                )
            row = (ts, mule, to, amount)
            rows.append((ts, int(EventType.PAYMENT), mule, to, amount, r, -1, -1))
            self.holds.append(ts - when)
            self.forwarded_cents += amount
            if to in set(self.roster.account.tolist()):
                self.chained += 1
                self.expected.add(row[:4])  # the next mule forwards it on in turn
        if not rows:
            return EventBatch.empty()
        cols = np.array([(*r, -1) if len(r) == 8 else r for r in rows], dtype=np.int64)
        batch = EventBatch.of(
            claim=cols[:, 8],
            ts=cols[:, 0],
            event_type=cols[:, 1],
            account_id=cols[:, 2],
            counterparty_id=cols[:, 3],
            amount_cents=cols[:, 4],
            rail=cols[:, 5],
            device=cols[:, 6],
            ip=cols[:, 7],
        )
        # Only the forwards out of this bank's mule accounts are online sessions (has_session).
        return with_sessions(batch, ctx.world, session_rng(ctx, self.name), SESSION.criminal())

    def figures(self, bank_account_years: float) -> dict[str, float]:
        used = np.array(sorted(self.first_in), dtype=np.int64)
        first = np.array([self.first_in[a] // DAY for a in used.tolist()], dtype=np.int64)
        opened = self._opened(used)
        return figures(
            used, first, opened, np.array(self.holds, dtype=np.int64), bank_account_years
        )

    def _opened(self, accounts: np.ndarray) -> np.ndarray:
        r = self.roster
        index = {int(a): i for i, a in enumerate(r.account.tolist())}
        return np.array([r.opened_day[index[int(a)]] for a in accounts.tolist()], dtype=np.int64)

    @property
    def job_victim_mules(self) -> int:
        return int((self.roster.kind == JOB_VICTIM).sum())
