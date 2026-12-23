"""A small in-memory stand-in for Redis, for tests that run without Docker (CI's test job).

Only the commands the real-time code uses. Like the real client (without decode_responses), it
returns bytes. The live-vs-offline check itself runs against the real Redis.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def _b(v: Any) -> bytes:
    if isinstance(v, bytes):
        return v
    if isinstance(v, float):
        return repr(v).encode()
    return str(v).encode()


def _bound(v: Any) -> tuple[float, bool]:
    """A score bound: (value, exclusive)."""
    s = v.decode() if isinstance(v, bytes) else str(v)
    exclusive = s.startswith("(")
    s = s.lstrip("(")
    return float(s), exclusive


def _in(score: float, lo: Any, hi: Any) -> bool:
    (a, ax), (b, bx) = _bound(lo), _bound(hi)
    return (score > a if ax else score >= a) and (score < b if bx else score <= b)


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[bytes, Any] = {}
        self.maxmemory = 0
        self.used_memory = 0

    # keys
    def exists(self, key: Any) -> int:
        return int(_b(key) in self.data)

    def ping(self) -> bool:
        return True

    def info(self, section: str = "") -> dict[str, Any]:
        return {"used_memory": self.used_memory, "maxmemory": self.maxmemory}

    # hashes
    def _h(self, key: Any) -> dict[bytes, bytes]:
        h: dict[bytes, bytes] = self.data.setdefault(_b(key), {})
        return h

    def hset(self, key: Any, field: Any = None, value: Any = None, mapping: Any = None) -> int:
        h = self._h(key)
        items = dict(mapping or {})
        if field is not None:
            items[field] = value
        new = sum(_b(f) not in h for f in items)
        for f, v in items.items():
            h[_b(f)] = _b(v)
        return new

    def hsetnx(self, key: Any, field: Any, value: Any) -> int:
        h = self._h(key)
        if _b(field) in h:
            return 0
        h[_b(field)] = _b(value)
        return 1

    def hget(self, key: Any, field: Any) -> bytes | None:
        value: bytes | None = self.data.get(_b(key), {}).get(_b(field))
        return value

    def hmget(self, key: Any, *fields: Any) -> list[bytes | None]:
        h = self.data.get(_b(key), {})
        return [h.get(_b(f)) for f in fields]

    def hgetall(self, key: Any) -> dict[bytes, bytes]:
        return dict(self.data.get(_b(key), {}))

    def hdel(self, key: Any, *fields: Any) -> int:
        h = self.data.get(_b(key), {})
        return sum(h.pop(_b(f), None) is not None for f in fields)

    def hincrby(self, key: Any, field: Any, amount: int = 1) -> int:
        h = self._h(key)
        value = int(h.get(_b(field), b"0")) + amount
        h[_b(field)] = _b(value)
        return value

    # sets
    def sadd(self, key: Any, *members: Any) -> int:
        s: set[bytes] = self.data.setdefault(_b(key), set())
        new = {_b(m) for m in members} - s
        s.update(new)
        return len(new)

    def sismember(self, key: Any, member: Any) -> bool:
        return _b(member) in self.data.get(_b(key), set())

    def scard(self, key: Any) -> int:
        return len(self.data.get(_b(key), set()))

    # sorted sets
    def zadd(self, key: Any, mapping: dict[Any, float]) -> int:
        z: dict[bytes, float] = self.data.setdefault(_b(key), {})
        new = sum(_b(m) not in z for m in mapping)
        for m, score in mapping.items():
            z[_b(m)] = float(score)
        return new

    def zcount(self, key: Any, lo: Any, hi: Any) -> int:
        return sum(_in(s, lo, hi) for s in self.data.get(_b(key), {}).values())

    def zremrangebyscore(self, key: Any, lo: Any, hi: Any) -> int:
        z = self.data.get(_b(key), {})
        gone = [m for m, s in z.items() if _in(s, lo, hi)]
        for m in gone:
            del z[m]
        return len(gone)

    def pipeline(self, transaction: bool = True) -> FakePipeline:
        return FakePipeline(self)


class FakePipeline:
    """Queues commands and runs them in order on `execute`, like a real pipeline."""

    def __init__(self, r: FakeRedis) -> None:
        self.r = r
        self.calls: list[Callable[[], Any]] = []

    def __getattr__(self, name: str) -> Callable[..., FakePipeline]:
        method = getattr(self.r, name)

        def queue(*args: Any, **kwargs: Any) -> FakePipeline:
            self.calls.append(lambda: method(*args, **kwargs))
            return self

        return queue

    def execute(self) -> list[Any]:
        out = [c() for c in self.calls]
        self.calls = []
        return out
