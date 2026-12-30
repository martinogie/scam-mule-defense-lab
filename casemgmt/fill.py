"""Fill the fraud-ops queue (Phase 7 step 5). Plan: docs/experiments/phase7_queue_plan.md.

Three kinds of item, from one simulated bank (full size, seed 20261129):
- held payments: every "hold and call" from Phase 6's live run of months 1-3;
- mule-freeze reviews: Phase 5's daily review list on the test months, with the chosen model;
- sanctions hits: screening made-up new customers and payees, plus planted altered listed names.

Then 30 items are set aside for Martins (fixed seed), and a simulated analyst works every other
item with the plan's fixed rules. Filling again adds nothing new (items are keyed by source).

Run: `python -m casemgmt.fill [--on-pc]` (reads several GB of simulation output; heavy job).
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import psycopg
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq
from psycopg.types.json import Jsonb

from casemgmt import calls, summaries
from casemgmt.queue import NewItem, add_item, record

SAMPLE_SEED = 20261230
SCREEN_SEED = 20261231  # made-up new customers and payees, and which listed names are planted
MARTINS = {"held_payment": 15, "mule_freeze": 10, "sanctions_hit": 5}
REVIEWER = "martins"
ANALYST = "simulated-analyst"
HOLD_DUE = timedelta(days=1)  # a held payment is released or stopped within a day
NEW_PEOPLE, NEW_BUSINESSES = 5_000, 1_000  # about a month of new customers and payees
PLANTED = 20  # altered listed names among them (planted true matches)

RUN = Path("data/sim/full-seed20261129-24m")
HOLDS = Path("data/stream/full-m01-03/decisions")
MULE_SCORES = Path("data/models/mule/full-seed20261129-24m-test-scores.parquet")
MULE_FEATURES = Path("data/features/mule-full-seed20261129-24m")
SCREENING_TUNE = Path("docs/experiments/phase7_screening_tune.json")
DAY = 86_400


@dataclass
class Prepared:
    """An item ready to add, with the simulation's side of it."""

    item: NewItem
    truth: str
    truth_detail: dict[str, Any] = field(default_factory=dict)
    answer: calls.CallAnswer | None = None
    analyst_outcome: str = ""  # what the simulated analyst decides


def sim_time(start: datetime, ts: int) -> datetime:
    """Simulated seconds since the run's first midnight, as a date and time (UTC)."""
    return start + timedelta(seconds=int(ts))


def run_start(run: Path) -> datetime:
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    return datetime.fromisoformat(manifest["config"]["start_date"]).replace(tzinfo=UTC)


# --- held payments --------------------------------------------------------------------------------


def hold_outcome(answer: calls.CallAnswer) -> str:
    """The simulated analyst's rule: stop when the call shows a scam or a stolen login."""
    return "stopped" if answer.shows in ("scam", "unauthorised") else "released"


def scam_case_of(
    payer: int, ts: int, cases: dict[int, list[tuple[int, str, bool]]]
) -> tuple[str, bool]:
    """The victim's scam case running at the time of the payment: (scam type, coached)."""
    running = [c for c in cases.get(payer, []) if c[0] * DAY <= ts]
    if not running:
        raise LookupError(f"no scam case for payer {payer} before {ts}")
    _, scam_type, coached = max(running)
    return scam_type, coached


def held_payments(run: Path = RUN, holds: Path = HOLDS) -> list[Prepared]:
    from features.definitions import MEANING, NAMES
    from serving.scoring import Scorer

    start = run_start(run)
    t = ds.dataset(holds, format="parquet").to_table(filter=pc.field("action") == "hold and call")
    rows = t.to_pylist()
    x = np.array([[r[n] for n in NAMES] for r in rows], dtype=np.float64)
    reasons = Scorer().reasons(x) if len(rows) else []
    ids = t["event_id"]
    src = ds.dataset(run / "truth" / "events", format="parquet", partitioning="hive").to_table(
        filter=(pc.field("month") <= 3) & pc.field("event_id").isin(ids),
        columns=["event_id", "source"],
    )
    source = dict(zip(src["event_id"].to_pylist(), src["source"].to_pylist(), strict=True))
    c = pq.read_table(run / "truth" / "scam_cases.parquet").to_pydict()
    cases: dict[int, list[tuple[int, str, bool]]] = defaultdict(list)
    for victim, day, kind, coached in zip(
        c["victim"], c["contact_day"], c["scam_type"], c["coached"], strict=True
    ):
        cases[int(victim)].append((int(day), str(kind), bool(coached)))
    out = []
    for r, why in zip(rows, reasons, strict=True):
        who = source[r["event_id"]]
        scam_type, coached = (
            scam_case_of(r["payer"], r["ts"], cases) if who == "scammers" else (None, False)
        )
        answer = calls.answer(who, str(r["event_id"]), scam_type=scam_type, coached=coached)
        raised = sim_time(start, r["ts"])
        features = {n: float(r[n]) for n in NAMES}
        out.append(
            Prepared(
                NewItem(
                    kind="held_payment",
                    source_ref=f"payment-{r['event_id']}",
                    customer_ref=f"A-{r['payer']}",
                    raised_at=raised,
                    due_by=raised + HOLD_DUE,
                    summary=summaries.held_payment(
                        r["amount_cents"], features, r["p"], [MEANING[w["feature"]] for w in why]
                    ),
                    amount_cents=int(r["amount_cents"]),
                    details={
                        "payee": f"A-{r['payee']}",
                        "score": round(float(r["p"]), 4),
                        "reasons": [w["feature"] for w in why],
                        "features": features,
                    },
                ),
                truth=who,
                truth_detail={"scam_type": scam_type, "coached": coached} if scam_type else {},
                answer=answer,
                analyst_outcome=hold_outcome(answer),
            )
        )
    return out


# --- mule-freeze reviews --------------------------------------------------------------------------


def mule_reviews(
    run: Path = RUN, scores: Path = MULE_SCORES, features: Path = MULE_FEATURES
) -> list[Prepared]:
    from models.mule.data import Split, read_rows
    from models.mule.evaluate import forwards_file
    from models.mule.features import HOUR
    from models.mule.review import REVIEW_HOUR, ReviewSettings, Truth, simulate
    from models.mule.timeline import RunInfo

    start = run_start(run)
    days = Split.of(RunInfo.load(run)).test
    truth = Truth.load(run, forwards_file(run, features))
    known = pq.read_table(run / "bank" / "known_mules.parquet")
    s = pq.read_table(scores)
    picks: list[tuple[int, int, str]] = []
    simulate(
        "queue",
        days,
        s["day"].to_numpy().astype(np.int64),
        s["account"].to_numpy().astype(np.int64),
        s["score"].to_numpy().astype(np.float64),
        known["account"].to_numpy().astype(np.int64),
        known["known_ts"].to_numpy().astype(np.int64),
        truth,
        ReviewSettings.approved(),
        picks,
    )
    score = {
        (d, a): v
        for d, a, v in zip(
            s["day"].to_pylist(), s["account"].to_pylist(), s["score"].to_pylist(), strict=True
        )
    }
    rows = read_rows(features, days)
    cols = ["day", "account", "age_days", "in_senders_7", "in_usd_7", "fwd_24h_share_7"]
    facts = {(r["day"], r["account"]): r for r in rows.select(cols).to_pylist()}
    mule_from = dict(zip(truth.mule_account.tolist(), truth.active_from.tolist(), strict=True))
    out = []
    for day, account, outcome in picks:
        f = facts[(day, account)]
        raised = sim_time(start, day * DAY)
        is_mule = account in mule_from and mule_from[account] <= day
        out.append(
            Prepared(
                NewItem(
                    kind="mule_freeze",
                    source_ref=f"account-{account}-day-{day}",
                    customer_ref=f"A-{account}",
                    raised_at=raised,
                    due_by=raised + timedelta(seconds=REVIEW_HOUR * HOUR),
                    summary=summaries.mule_review(
                        score[(day, account)],
                        int(f["age_days"]),
                        int(f["in_senders_7"]),
                        round(f["in_usd_7"] * 100),
                        float(f["fwd_24h_share_7"]),
                    ),
                    amount_cents=round(f["in_usd_7"] * 100),
                    details={"score": round(score[(day, account)], 4), "day": day},
                ),
                truth="mule" if is_mule else "honest",
                truth_detail={"lookalike": truth.role.get(account)} if not is_mule else {},
                analyst_outcome=outcome,
            )
        )
    return out


# --- sanctions hits -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Screened:
    name: str
    kind: str
    birth_year: int | None
    country: str | None
    planted_entry: str | None = None  # the listed entry this name was altered from, if planted
    alteration: str | None = None


def screened_names(rows: Sequence[Any], seed: int = SCREEN_SEED) -> list[Screened]:
    """Made-up new customers and payees, with PLANTED altered listed names (step 3 test half)."""
    from models.screening import evaluate as ev
    from models.screening.matcher import ORGANISATION, PERSON
    from scamsim import names as fake

    rng = np.random.default_rng(seed)
    people = fake.draw_people(NEW_PEOPLE, rng)
    born = ev.LIST_YEAR - rng.integers(18, 90, size=NEW_PEOPLE)
    businesses = fake.draw_businesses(NEW_BUSINESSES, rng)
    out = [Screened(people.full(i), PERSON, int(born[i]), None) for i in range(NEW_PEOPLE)]
    out += [Screened(businesses.full(i), ORGANISATION, None, "us") for i in range(NEW_BUSINESSES)]
    pool = [c for c in ev.cases(rows, ev.TEST, seed) if c.alteration != ev.AS_LISTED]
    planted = random.Random(seed).sample(pool, min(PLANTED, len(pool)))  # noqa: S311 - not security
    for c in planted:
        country = c.country if c.kind == ORGANISATION else None
        out.append(Screened(c.query, c.kind, c.birth_year, country, c.entry_id, c.alteration))
    random.Random(seed).shuffle(out)  # noqa: S311 - planted names don't sit at the end
    return out


def sanctions_outcome(hit: Any, birth_year: int | None, country: str | None) -> str:
    """The simulated analyst's rule: confirm only when a detail agrees, else clear."""
    from models.screening.matcher import BIRTH_YEAR_GAP

    year_agrees = birth_year is not None and any(
        abs(birth_year - y) <= BIRTH_YEAR_GAP for y in hit.birth_years
    )
    country_agrees = country is not None and country in hit.countries
    return "confirmed" if year_agrees or country_agrees else "cleared"


def sanctions_hits(
    start: datetime, days: tuple[int, int], threshold: float, rows: Sequence[Any] | None = None
) -> list[Prepared]:
    from intel.sanctions import read_names
    from models.screening.matcher import PERSON, from_rows

    rows = rows if rows is not None else read_names()
    screener = from_rows(rows)
    out = []
    names = screened_names(rows)
    for i, s in enumerate(names):
        alerts, _ = screener.screen(s.name, s.kind, threshold, s.birth_year, s.country)
        if not alerts:
            continue
        hit = alerts[0]
        day = days[0] + i * (days[1] - days[0]) // len(names)
        raised = sim_time(start, day * DAY + 9 * 3600)
        who = "new customer" if s.kind == PERSON else "new payee (business)"
        planted = s.planted_entry is not None
        out.append(
            Prepared(
                NewItem(
                    kind="sanctions_hit",
                    source_ref=f"screen-{SCREEN_SEED}-{i}",
                    customer_ref=f"N-{i:05d}",
                    raised_at=raised,
                    due_by=raised + timedelta(days=1),
                    summary=summaries.sanctions_hit(
                        s.name,
                        who,
                        hit.listed_name,
                        hit.source,
                        hit.method,
                        hit.score,
                        hit.birth_years,
                        hit.countries,
                    ),
                    details={
                        "screened_name": s.name,
                        "birth_year": s.birth_year,
                        "country": s.country,
                        "listed_entry": hit.entry_id,
                        "listed_name": hit.listed_name,
                        "source": hit.source,
                        "method": hit.method,
                        "score": round(hit.score, 4),
                        "other_hits": len(alerts) - 1,
                    },
                ),
                truth="planted" if planted else "namesake",
                truth_detail=(
                    {"alteration": s.alteration, "right_entry": s.planted_entry == hit.entry_id}
                    if planted
                    else {}
                ),
                analyst_outcome=sanctions_outcome(hit, s.birth_year, s.country),
            )
        )
    return out


# --- writing --------------------------------------------------------------------------------------


def write(conn: psycopg.Connection, prepared: Iterable[Prepared]) -> dict[str, int]:
    """Add the items and their simulation side. Returns how many were new, per kind."""
    added: dict[str, int] = defaultdict(int)
    for p in prepared:
        with conn.transaction():
            item_id, new = add_item(conn, p.item)
            if not new:
                continue
            added[p.item.kind] += 1
            conn.execute(
                "insert into simulation.item_truth (item_id, truth, detail) values (%s, %s, %s)",
                (item_id, p.truth, Jsonb(p.truth_detail | {"analyst": p.analyst_outcome})),
            )
            if p.answer is not None:
                conn.execute(
                    "insert into simulation.call_answers (item_id, answer, shows)"
                    " values (%s, %s, %s)",
                    (item_id, p.answer.text, p.answer.shows),
                )
    return dict(added)


def set_aside(conn: psycopg.Connection, seed: int = SAMPLE_SEED) -> dict[str, list[int]]:
    """Martins' 30 items: a fixed random draw within each kind, made once."""
    have = conn.execute("select kind, item_id from simulation.assignments").fetchall()
    if have:
        out: dict[str, list[int]] = defaultdict(list)
        for kind, item_id in have:
            out[kind].append(item_id)
        return dict(out)
    rng = random.Random(seed)  # noqa: S311 - a sample, not security
    out = {}
    for kind, n in MARTINS.items():
        ids = [
            r[0]
            for r in conn.execute(
                "select item_id from fraud_ops.items where kind = %s order by item_id", (kind,)
            ).fetchall()
        ]
        out[kind] = sorted(rng.sample(ids, min(n, len(ids))))
        with conn.transaction():
            for item_id in out[kind]:
                conn.execute(
                    "insert into simulation.assignments (item_id, kind, reviewer)"
                    " values (%s, %s, %s)",
                    (item_id, kind, REVIEWER),
                )
    return out


def work_the_rest(conn: psycopg.Connection) -> int:
    """The simulated analyst decides every open item not set aside for Martins."""
    rows = conn.execute(
        "select i.item_id, i.kind, i.raised_at, t.detail ->> 'analyst', a.answer, a.shows"
        " from fraud_ops.items i"
        " join fraud_ops.item_state s using (item_id)"
        " join simulation.item_truth t using (item_id)"
        " left join simulation.call_answers a using (item_id)"
        " where s.status = 'open'"
        " and item_id not in (select item_id from simulation.assignments)"
        " order by i.item_id"
    ).fetchall()
    for item_id, kind, raised_at, outcome, answer, shows in rows:
        with conn.transaction():
            if kind == "held_payment":
                record(
                    conn,
                    item_id,
                    "call",
                    ANALYST,
                    raised_at,
                    details={"answer": answer, "shows": shows},
                )
            record(conn, item_id, "decided", ANALYST, raised_at, outcome=outcome)
    return len(rows)


def batched(items: Sequence[Prepared], size: int = 500) -> Iterator[Sequence[Prepared]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def fill(conn: psycopg.Connection, run: Path = RUN) -> dict[str, Any]:
    from models.mule.data import Split
    from models.mule.timeline import RunInfo

    threshold = float(json.loads(SCREENING_TUNE.read_text(encoding="utf-8"))["threshold"])
    added: dict[str, int] = defaultdict(int)
    test_days = Split.of(RunInfo.load(run)).test
    for prepared in (
        held_payments(run),
        mule_reviews(run),
        sanctions_hits(run_start(run), test_days, threshold),
    ):
        for chunk in batched(prepared):
            for kind, n in write(conn, chunk).items():
                added[kind] += n
    sample = set_aside(conn)
    worked = work_the_rest(conn)
    return {"added": dict(added), "martins": sample, "worked_by_analyst": worked}


def main(argv: list[str] | None = None) -> int:
    from casemgmt.db import connect, migrate
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description="Fill the fraud-ops queue (Phase 7 step 5).")
    parser.add_argument("--on-pc", action="store_true", help="PC-only run; skip the quiet window")
    args = parser.parse_args(argv)

    def work() -> None:
        with connect() as conn:
            migrate(conn)
            print(json.dumps(fill(conn), indent=2, default=str))

    if args.on_pc:
        work()
        return 0
    return run_heavy_job("Fill the fraud-ops queue", work)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
