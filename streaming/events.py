"""What travels on the Kafka event topic, and how (Phase 6 step 1).

Every message is one bank-visible event: the columns of the run's `bank/events` files, in a fixed
order, written as a compact JSON list. A list (not an object) keeps the messages small: three
simulated months are about 32 million events. The order is the schema; `SCHEMA_VERSION` changes
if it ever does, and every message carries it in a header so a reader can refuse what it can't read.

Nothing from the simulator's hidden truth is ever put on the stream.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import NamedTuple

import pyarrow.parquet as pq

SCHEMA_VERSION = b"1"


class Event(NamedTuple):
    """One bank-visible event, exactly as the run wrote it (-1 means "none" or "not recorded")."""

    event_id: int
    ts: int  # seconds since the run started (simulated time, never the wall clock)
    event_type: int
    account: int
    counterparty: int
    amount_cents: int
    rail: int
    device: int
    ip: int
    claim: int
    reported_type: int
    on_call: int
    remote_access: int
    confirm_s: int
    pasted: int


FIELDS: tuple[str, ...] = Event._fields


def encode(event: Event) -> bytes:
    return json.dumps(list(event), separators=(",", ":")).encode()


def decode(payload: bytes) -> Event:
    return Event(*json.loads(payload))


class Fingerprint:
    """A running SHA-256 over the encoded messages, in order: two streams with the same count and
    fingerprint carried exactly the same events in exactly the same order."""

    def __init__(self) -> None:
        self._h = hashlib.sha256()
        self.count = 0

    def add(self, payload: bytes) -> None:
        self._h.update(len(payload).to_bytes(4, "big"))
        self._h.update(payload)
        self.count += 1

    def hexdigest(self) -> str:
        return self._h.hexdigest()


def day_files(run: Path, months: Iterable[int]) -> list[Path]:
    """The run's bank-visible event files for these months (1-based), in time order."""
    files: list[Path] = []
    for m in months:
        files += sorted((run / "bank" / "events" / f"month={m:02d}").glob("*.parquet"))
    return files


def read_events(run: Path, months: Iterable[int]) -> Iterator[Event]:
    """Every bank-visible event of these months, in time order (each day file already is)."""
    for path in day_files(run, months):
        t = pq.read_table(path, columns=list(FIELDS))
        columns = [t.column(name).to_pylist() for name in FIELDS]
        for values in zip(*columns, strict=True):
            yield Event(*values)


def month_range(text: str) -> range:
    """ "1-3" -> months 1, 2, 3; "2" -> month 2."""
    first, _, last = text.partition("-")
    return range(int(first), int(last or first) + 1)
