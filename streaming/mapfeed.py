"""The live map's feed: payments and the live model's decisions, pushed to the map as they happen.

Why a feed, and not the page reading Kafka or Redis itself: those are the bank's back-office
stores. They have no idea of a visitor. A page that could read them would have to carry their
password, and anyone could copy it and then read, change or wipe everything (CLAUDE.md: only
public endpoints ever face the internet; Redis, Kafka and PostgreSQL never do). The feed sits in
between. It reads the event and decision topics inside the private network, keeps only what the
map draws, and sends it one way to the browser (Server-Sent Events: a plain HTTP response that
never ends). It has no Redis password and cannot write anything. Account numbers never leave it:
the page only sees positions in its own list of map points.

Commands (docs/runbooks/realtime.md, section 7, "The live map"):

    python -m streaming.mapfeed nodes RUN --out site/map/data [--on-pc]
        Once per run. The population (the simulator's setup only, no simulated days) becomes the
        map's points, plus two private lookups in data/stream/map: neutral account number -> map
        point, and which payments were scams or mule forwards (from the run's truth tree: the
        map has always shown them; no model reads these files).
    python -m streaming.mapfeed day RUN --decisions DIR --out site/map/data [--day N]
        The fallback: one recorded day with the live model's decisions, shown when the feed is
        off (Phase 10: "replay works with the VM off").
    uvicorn --factory streaming.mapfeed:make_app   (compose service `mapfeed`, profile live)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import threading
import time
from collections import deque
from collections.abc import AsyncIterator, Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from features.definitions import SCORED_RAILS
from models.policy.costs import ACTIONS
from scamsim.events import SECONDS_PER_DAY, EventType, Rail
from scamsim.labels import Pseudonyms
from scamsim.viz import GROUPS, MULE_FORWARD, ORDINARY, SCAM, Nodes, build_nodes
from streaming.events import Event, decode

PRIVATE = Path("data/stream/map")
SITE_DATA = Path("site/map/data")
GROUP_CODE = {g: i for i, g in enumerate(GROUPS)}
# Accounts at this bank: their payments out are scored, so the feed waits for the decision.
BANK_GROUPS = frozenset(GROUP_CODE[g] for g in ("customer", "business", "mule"))
# the rails the model scores (as streaming.state.is_scored): card payments never get a decision,
# so waiting for one would only hold up every payment behind them
_SCORED_RAILS = frozenset(SCORED_RAILS)
NOT_SCORED = -1  # action code for payments the bank doesn't score (money arriving from elsewhere)
WAIT_FOR_DECISION_S = 15.0
KEEP_ROWS = 6_000  # what a page that just opened gets first: a few simulated minutes
MAX_VIEWERS = 50
PUSH_EVERY_S = 0.5


# --- The lookups ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Lookup:
    """Neutral account number -> map point, and payment -> scam/mule flag. Sorted arrays, not
    dicts: a million accounts as a Python dict would take several hundred MB."""

    neutral: np.ndarray  # int64, sorted
    point: np.ndarray  # int32, the map point of each neutral number
    group: np.ndarray  # uint8, the group of each map point (GROUPS order)
    flag_ids: np.ndarray  # int64, sorted event ids of scam payments and mule forwards
    flags: np.ndarray  # uint8, SCAM or MULE_FORWARD
    _spare: dict[int, np.ndarray] = field(default_factory=dict, compare=False)

    def point_of(self, account: int, scam_payee: bool = False) -> int:
        """The account's map point. Accounts opened during the run (a scam gang's fresh account
        after a block) aren't in the setup's population: they get a stand-in point of their kind,
        always the same one for the same account."""
        i = int(np.searchsorted(self.neutral, account))
        if i < len(self.neutral) and self.neutral[i] == account:
            return int(self.point[i])
        kind = GROUP_CODE["scam_account" if scam_payee else "person_elsewhere"]
        if kind not in self._spare:
            self._spare[kind] = np.flatnonzero(self.group == kind)
        spare = self._spare[kind]
        return int(spare[account % len(spare)]) if len(spare) else 0

    def flag_of(self, event_id: int) -> int:
        i = int(np.searchsorted(self.flag_ids, event_id))
        if i < len(self.flag_ids) and self.flag_ids[i] == event_id:
            return int(self.flags[i])
        return ORDINARY

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        np.savez(
            folder / "lookup.npz",
            neutral=self.neutral,
            point=self.point,
            group=self.group,
            flag_ids=self.flag_ids,
            flags=self.flags,
        )

    @classmethod
    def load(cls, folder: Path) -> Lookup:
        with np.load(folder / "lookup.npz") as z:
            return cls(z["neutral"], z["point"], z["group"], z["flag_ids"], z["flags"])


def lookup_from_nodes(nodes: Nodes, ids: Pseudonyms) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The run's files use neutral numbers (scamsim.labels.Pseudonyms); the population uses the
    simulator's own. Scrambling the population's numbers with the run's key joins the two."""
    accounts = np.fromiter(nodes.index.keys(), dtype=np.int64, count=len(nodes.index))
    points = np.fromiter(nodes.index.values(), dtype=np.int32, count=len(nodes.index))
    neutral = ids(accounts)
    order = np.argsort(neutral)
    group = np.array([GROUP_CODE[r["g"]] for r in nodes.records], dtype=np.uint8)
    return neutral[order], points[order], group


def scam_flags(
    truth_days: Iterable[pa.Table], bank_days: Iterable[pa.Table], payer_group: Callable[[int], int]
) -> tuple[np.ndarray, np.ndarray]:
    """Which payments were scams and which were mules forwarding money, as scamsim.viz decides:
    every payment the scammers plug-in makes is a scam; a mule's payment is a scam when the payer
    is a victim at another bank (money arriving), else the mule passing it on."""
    ids: list[np.ndarray] = []
    flags: list[np.ndarray] = []
    for truth, bank in zip(truth_days, bank_days, strict=True):
        made = truth.filter(pc.is_in(truth["source"], pa.array(["scammers", "mules"])))
        if made.num_rows == 0:
            continue
        pay = bank.filter(
            pc.and_(
                pc.is_in(bank["event_id"], made["event_id"]),
                pc.equal(bank["event_type"], int(EventType.PAYMENT)),
            )
        )
        source = dict(zip(made["event_id"].to_pylist(), made["source"].to_pylist(), strict=True))
        eid = pay["event_id"].to_numpy()
        payer = pay["account"].to_numpy()
        f = np.empty(len(eid), dtype=np.uint8)
        for k, (e, a) in enumerate(zip(eid, payer, strict=True)):
            if source[int(e)] == "scammers":
                f[k] = SCAM
            else:
                elsewhere = payer_group(int(a)) == GROUP_CODE["person_elsewhere"]
                f[k] = SCAM if elsewhere else MULE_FORWARD
        ids.append(eid.astype(np.int64))
        flags.append(f)
    if not ids:
        return np.empty(0, np.int64), np.empty(0, np.uint8)
    all_ids, all_flags = np.concatenate(ids), np.concatenate(flags)
    order = np.argsort(all_ids)
    return all_ids[order], all_flags[order]


# --- The public files ---------------------------------------------------------------------------


def public_nodes(nodes: Nodes) -> tuple[dict[str, list[int]], dict[str, list[list[Any]]]]:
    """nodes.json: two columns (group, home metro) for every map point, about a million of them,
    so the page loads quickly. people.json: the details shown when a visitor clicks a customer
    or a business (fake names), fetched only then."""
    g = [GROUP_CODE[r["g"]] for r in nodes.records]
    m = [int(r.get("m", -1)) for r in nodes.records]
    customers: list[list[Any]] = []
    businesses: list[list[Any]] = []
    for i, r in enumerate(nodes.records):
        if r["g"] == "customer":
            customers.append(
                [
                    i,
                    r["id"],
                    r["name"],
                    r["age"],
                    r["band"],
                    r["acct_days"],
                    int(r["digital"]),
                    r["usual"],
                ]
            )
        elif r["g"] == "business":
            businesses.append([i, r["id"], r["name"], r["staff"], r["acct_days"]])
    return {"g": g, "m": m}, {"customer": customers, "business": businesses}


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")


def write_rows(path: Path, rows: list[list[Any]]) -> None:
    """A JSON array with one row per line (easy to read and diff)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[\n" + ",\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n]\n",
        encoding="utf-8",
    )


def write_meta(out: Path, update: dict[str, Any]) -> dict[str, Any]:
    path = out / "meta.json"
    meta = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    meta.update(update)
    path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


# --- One recorded day (the fallback) ----------------------------------------------------------


def action_code(action: str | None) -> int:
    """The action's place in ACTIONS. "allow (rail not acted on)": scored, but the policy only acts
    on final rails, so for the map it is an allow."""
    if action is not None and action.startswith("allow"):
        return ACTIONS.index("allow")
    return ACTIONS.index(action) if action in ACTIONS else NOT_SCORED


def day_rows(
    bank_day: pa.Table, decisions: dict[int, str], lookup: Lookup, start_ts: int
) -> list[list[int]]:
    """[second of the day, payer point, payee point, cents, rail, flag, action] for every
    payment of one day; action is the live model's (models.policy.costs.ACTIONS) or -1."""
    pay = bank_day.filter(pc.equal(bank_day["event_type"], int(EventType.PAYMENT)))
    cols = [
        pay[c].to_pylist()
        for c in ("event_id", "ts", "account", "counterparty", "amount_cents", "rail")
    ]
    rows = []
    for eid, ts, payer, payee, cents, rail in zip(*cols, strict=True):
        flag = lookup.flag_of(eid)
        rows.append(
            [
                int(ts - start_ts),
                lookup.point_of(payer),
                lookup.point_of(payee, scam_payee=flag == SCAM),
                int(cents),
                int(rail),
                flag,
                action_code(decisions.get(eid)),
            ]
        )
    return rows


def read_decisions(folder: Path, lo: int, hi: int) -> dict[int, str]:
    """The recorded decisions (processor --record) with lo <= ts < hi."""
    out: dict[int, str] = {}
    for part in sorted(folder.glob("part-*.parquet")):
        t = pq.read_table(part, columns=["event_id", "ts", "action"])
        t = t.filter(pc.and_(pc.greater_equal(t["ts"], lo), pc.less(t["ts"], hi)))
        out.update(zip(t["event_id"].to_pylist(), t["action"].to_pylist(), strict=True))
    return out


# --- The live feed --------------------------------------------------------------------------------


@dataclass
class Waiting:
    event_id: int
    row: list[int]
    since: float
    needs_decision: bool


class Feed:
    """Joins each payment on the event topic with its decision from the decision topic, in the
    stream's order, and keeps the latest rows for the pages that are watching.

    A payment the model scores (by an account at this bank, on a non-card rail) is held back until
    its decision arrives (at most WAIT_FOR_DECISION_S); card payments and money arriving from other
    banks aren't scored and go straight on."""

    def __init__(self, lookup: Lookup, clock: Callable[[], float] = time.monotonic) -> None:
        self.lookup = lookup
        self.clock = clock
        self.waiting: deque[Waiting] = deque()
        self.by_id: dict[int, Waiting] = {}
        self.early: dict[int, int] = {}  # decisions that arrived before their payment
        self.rows: deque[tuple[int, list[int]]] = deque(maxlen=KEEP_ROWS)
        self.seq = 0
        self.latest_ts = -1
        self.lock = threading.Lock()
        self.stats = {"payments": 0, "decided": 0, "timed_out": 0}

    def event(self, e: Event) -> None:
        self.latest_ts = max(self.latest_ts, e.ts)
        if e.event_type != EventType.PAYMENT:
            return
        flag = self.lookup.flag_of(e.event_id)
        payer = self.lookup.point_of(e.account)
        row = [
            e.ts,
            payer,
            self.lookup.point_of(e.counterparty, scam_payee=flag == SCAM),
            e.amount_cents,
            e.rail,
            flag,
            self.early.pop(e.event_id, NOT_SCORED),
        ]
        scored_here = int(self.lookup.group[payer]) in BANK_GROUPS and e.rail in _SCORED_RAILS
        w = Waiting(e.event_id, row, self.clock(), scored_here and row[6] == NOT_SCORED)
        self.waiting.append(w)
        if w.needs_decision:
            self.by_id[e.event_id] = w
        self.stats["payments"] += 1

    def decision(self, payment_id: int, action: str) -> None:
        w = self.by_id.pop(payment_id, None)
        if w is None:
            if len(self.early) < 100_000:
                self.early[payment_id] = action_code(action)
            return
        w.row[6] = action_code(action)
        w.needs_decision = False
        self.stats["decided"] += 1

    def release(self) -> int:
        """Move the payments that are ready (in order) to the rows the pages see."""
        now, n = self.clock(), 0
        with self.lock:
            while self.waiting:
                w = self.waiting[0]
                if w.needs_decision and now - w.since < WAIT_FOR_DECISION_S:
                    break
                if w.needs_decision:
                    self.stats["timed_out"] += 1
                    self.by_id.pop(w.event_id, None)
                self.waiting.popleft()
                self.seq += 1
                self.rows.append((self.seq, w.row))
                n += 1
        return n

    def since(self, seq: int) -> tuple[int, list[list[int]]]:
        """Rows after `seq` (all kept rows for a new page, seq < 0) and the newest seq."""
        with self.lock:
            rows = [r for s, r in self.rows if s > seq]
            return self.seq, rows


def run_consumer(
    feed: Feed, consumer: Any, events: str, decisions: str, stop: threading.Event
) -> None:  # pragma: no cover - needs Kafka
    """Read both topics, from a little before their ends, until `stop` is set."""
    from confluent_kafka import TopicPartition

    parts = []
    for topic, back in ((events, 60_000), (decisions, 10_000)):
        _, high = consumer.get_watermark_offsets(TopicPartition(topic, 0), timeout=10)
        parts.append(TopicPartition(topic, 0, max(0, high - back)))
    consumer.assign(parts)
    while not stop.is_set():
        for m in consumer.consume(5_000, timeout=0.5):
            if m.error() or m.value() is None:
                continue
            if m.topic() == events:
                feed.event(decode(m.value()))
            else:
                d = json.loads(m.value())
                feed.decision(int(d["payment_id"]), str(d["action"]))
        feed.release()


def sse(feed: Feed, every_s: float = PUSH_EVERY_S, rounds: int | None = None) -> AsyncIterator[str]:
    """The stream one page receives: every half second the new rows and the stream's clock."""

    async def gen() -> AsyncIterator[str]:
        seq, n = -1, 0
        yield "retry: 5000\n\n"
        while rounds is None or n < rounds:
            seq, rows = feed.since(seq)
            body = json.dumps({"t": feed.latest_ts, "rows": rows}, separators=(",", ":"))
            yield f"id: {seq}\ndata: {body}\n\n"
            n += 1
            await asyncio.sleep(every_s)

    return gen()


def make_app(feed: Feed | None = None, rounds: int | None = None) -> Any:
    """The feed's web service: GET /feed (the stream) and GET /health. Read-only; no cookies."""
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import StreamingResponse

    app = FastAPI(title="Live map feed", docs_url=None, redoc_url=None, openapi_url=None)
    origins = os.environ.get("MAP_ORIGINS", "http://127.0.0.1:8765,http://localhost:8765")
    app.add_middleware(
        CORSMiddleware, allow_origins=origins.split(","), allow_methods=["GET"], allow_headers=[]
    )
    state: dict[str, Any] = {"viewers": 0, "feed": feed}

    if feed is None:  # pragma: no cover - needs Kafka

        @app.on_event("startup")
        def start() -> None:
            from confluent_kafka import Consumer

            from streaming.kafka import consumer_config, decisions_topic, events_topic

            tag = os.environ["MAP_TAG"]
            live = Feed(Lookup.load(PRIVATE))
            state["feed"] = live
            consumer = Consumer(
                {**consumer_config(f"mapfeed-{tag}-{time.time_ns()}"), "enable.auto.commit": False}
            )
            stop = threading.Event()
            state["stop"] = stop
            threading.Thread(
                target=run_consumer,
                args=(live, consumer, events_topic(tag), decisions_topic(tag), stop),
                daemon=True,
            ).start()

    @app.get("/health")
    def health() -> dict[str, Any]:
        f: Feed | None = state["feed"]
        if f is None:
            raise HTTPException(503, "starting")
        return {"latest_ts": f.latest_ts, "viewers": state["viewers"], **f.stats}

    @app.get("/feed")
    async def stream() -> StreamingResponse:
        f: Feed | None = state["feed"]
        if f is None or state["viewers"] >= MAX_VIEWERS:
            raise HTTPException(503, "busy, try again shortly")
        state["viewers"] += 1

        async def body() -> AsyncIterator[str]:
            try:
                async for chunk in sse(f, rounds=rounds):
                    yield chunk
            finally:
                state["viewers"] -= 1

        return StreamingResponse(
            body(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    return app


# --- Command line -----------------------------------------------------------------------------


def _manifest(run: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    return data


def _day_files(run: Path, tree: str) -> list[Path]:
    return sorted((run / tree / "events").glob("month=*/*.parquet"))


def build(run: Path, out: Path, live_url: str) -> None:
    """The `nodes` command: the population, the lookups and the static files."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.agents.population import BusinessesPlugin, CustomersPlugin, OutsidePlugin
    from scamsim.config import load_config
    from scamsim.engine import Simulation
    from scamsim.population import load_metros
    from scamsim.viz import LastDay

    cfg = _manifest(run)["config"]
    config = load_config(cfg["name"])
    if config.seed != cfg["seed"]:
        from dataclasses import replace

        config = replace(config, seed=cfg["seed"])
    sim = Simulation(config)
    world = sim.run(LastDay(), days=0)  # setup only: who exists, not what they do
    people = next(p for p in sim.plugins if isinstance(p, CustomersPlugin)).table
    firms = next((p.table for p in sim.plugins if isinstance(p, BusinessesPlugin)), None)
    outside = next((p.table for p in sim.plugins if isinstance(p, OutsidePlugin)), None)
    nodes = build_nodes(world, people, firms, outside.metro if outside else None, 0, everyone=True)
    neutral, point, group = lookup_from_nodes(nodes, Pseudonyms(config.seed))
    print(f"{len(nodes.records):,} map points ({len(neutral):,} accounts)")

    def payer_group(a: int) -> int:
        i = int(np.searchsorted(neutral, a))
        return int(group[point[i]]) if i < len(neutral) and neutral[i] == a else -1

    truth = (pq.read_table(f, columns=["event_id", "source"]) for f in _day_files(run, "truth"))
    bank = (
        pq.read_table(f, columns=["event_id", "event_type", "account"])
        for f in _day_files(run, "bank")
    )
    flag_ids, flags = scam_flags(truth, bank, payer_group)
    print(
        f"{int((flags == SCAM).sum()):,} scam payments, {int((flags == MULE_FORWARD).sum()):,}"
        " mule forwards in the run"
    )
    Lookup(neutral, point, group, flag_ids, flags).save(PRIVATE)
    cols, people_rows = public_nodes(nodes)
    write_json(out / "nodes.json", cols)
    write_json(out / "people.json", people_rows)
    metros = load_metros()
    write_rows(
        out / "metros.json",
        [
            [metros.name[i], float(metros.lat[i]), float(metros.lon[i]), int(metros.population[i])]
            for i in range(len(metros))
        ],
    )
    write_meta(
        out,
        {
            "format": 2,
            "population": "simulated (scamsim): every customer, business and outside account",
            "config": cfg["name"],
            "seed": cfg["seed"],
            "run": run.name,
            "start_date": cfg["start_date"],
            "groups": list(GROUPS),
            "rails": [r.name for r in Rail],
            "actions": list(ACTIONS),
            "age_bands": ["18-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"],
            "nodes": len(nodes.records),
            "customers": len(people_rows["customer"]),
            "event_fields": ["second", "payer", "payee", "cents", "rail", "flag", "action"],
            "flags": {"0": "ordinary", "1": "scam payment", "2": "mule forwards it"},
            "live_url": live_url,
        },
    )


def snapshot(run: Path, decisions: Path, out: Path, day: int | None) -> None:
    """The `day` command: one recorded day, with the live model's decisions."""
    lookup = Lookup.load(PRIVATE)
    files = _day_files(run, "bank")
    start = date.fromisoformat(_manifest(run)["config"]["start_date"])
    have = {(date.fromisoformat(f.stem) - start).days: f for f in files}
    if day is None:  # the day with the most scam payments among the days that were scored
        day = busiest_scam_day(lookup, have, sorted(read_decisions_days(decisions)))
    lo = day * SECONDS_PER_DAY
    rows = day_rows(
        pq.read_table(
            have[day],
            columns=[
                "event_id",
                "ts",
                "event_type",
                "account",
                "counterparty",
                "amount_cents",
                "rail",
            ],
        ),
        read_decisions(decisions, lo, lo + SECONDS_PER_DAY),
        lookup,
        lo,
    )
    write_rows(out / "events.json", rows)
    when = datetime.fromisoformat(have[day].stem)
    meta = write_meta(
        out,
        {
            "events_source": "simulated",
            "events": len(rows),
            "day": f"{when:%A} {when.day} {when:%B %Y}",
            "day_index": day,
            "note": "every payment of one simulated day, with the live model's decisions",
        },
    )
    scored = sum(1 for r in rows if r[6] != NOT_SCORED)
    print(f"{meta['day']}: {len(rows):,} payments, {scored:,} scored by the live model")


def read_decisions_days(folder: Path) -> set[int]:
    days: set[int] = set()
    for part in sorted(folder.glob("part-*.parquet")):
        ts = pq.read_table(part, columns=["ts"])["ts"]
        days.update(int(d) for d in np.unique(ts.to_numpy() // SECONDS_PER_DAY))
    return days


def busiest_scam_day(lookup: Lookup, have: dict[int, Path], days: list[int]) -> int:
    """Among `days`, the one with the most scam payments (a quiet day shows little)."""
    best, most = days[0], -1
    for d in days:
        if d not in have:
            continue
        ids = pq.read_table(have[d], columns=["event_id"])["event_id"].to_numpy()
        n = int(np.isin(ids, lookup.flag_ids[lookup.flags == SCAM]).sum())
        if n > most:
            best, most = d, n
    return best


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    from scamsim.schedule_guard import QuietWindowError, ensure_not_quiet

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    nd = sub.add_parser("nodes", help="the map's points and the feed's private lookups")
    nd.add_argument("run", type=Path)
    nd.add_argument("--out", type=Path, default=SITE_DATA)
    nd.add_argument("--live-url", default="http://127.0.0.1:18100/feed")
    nd.add_argument(
        "--on-pc",
        action="store_true",
        help="running on Martins' PC (never the VM or Databricks): quiet windows do not apply",
    )
    dy = sub.add_parser("day", help="one recorded day with the live model's decisions")
    dy.add_argument("run", type=Path)
    dy.add_argument("--decisions", type=Path, required=True)
    dy.add_argument("--out", type=Path, default=SITE_DATA)
    dy.add_argument("--day", type=int, help="day of the run (default: most scam payments)")
    args = parser.parse_args(argv)
    if args.cmd == "nodes":
        if not args.on_pc:
            try:
                ensure_not_quiet("live map population", now)
            except QuietWindowError as skipped:
                print(skipped)
                return 0
        build(args.run, args.out, args.live_url)
        return 0
    snapshot(args.run, args.decisions, args.out, args.day)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
