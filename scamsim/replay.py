"""The live feed: a written run's bank-visible events, one at a time, in time order (step 7).

    uv run python -m scamsim.replay data/sim/dev-seed20261129-2m --limit 5

Phase 6 replays these into Kafka as if they were happening now. Only the bank tree is read, so
the feed carries nothing the bank couldn't see (neutral identifiers, no truth).
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from scamsim.events import EventType


def replay(folder: Path) -> Iterator[dict[str, Any]]:
    """Every bank-visible event of the run, day file by day file (each already in time order)."""
    for path in sorted((folder / "bank" / "events").rglob("*.parquet")):
        yield from pq.read_table(path).to_pylist()


def describe(event: dict[str, Any]) -> dict[str, Any]:
    return {**event, "event_type": EventType(event["event_type"]).name}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args(argv)
    for i, event in enumerate(replay(args.folder)):
        if i >= args.limit:
            break
        print(json.dumps(describe(event)))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
