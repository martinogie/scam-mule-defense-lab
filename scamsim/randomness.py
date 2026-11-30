"""Seeded random numbers, one independent stream per plug-in per day.

A run must repeat exactly from its seed (Phase 2 "done when"). A single shared random generator
would make that fragile: adding one new agent type (say, the AML Lab's laundering agents) would
shift every random number drawn after it, and the whole bank would change. So each plug-in gets its
own stream for each day, derived from (seed, plug-in name, day). Adding, removing or reordering a
plug-in never changes what the others draw.

The streams use NumPy's SeedSequence, which is designed for exactly this ("spawn keys"), with the
PCG64 generator named explicitly so a future NumPy default can't silently change the numbers.
"""

from __future__ import annotations

import hashlib

import numpy as np


def _key_part(part: str | int) -> int:
    if isinstance(part, int):
        if part < 0:
            raise ValueError("stream key numbers must be 0 or more")
        return part
    # Python's built-in hash() changes between runs; SHA-256 never does.
    return int.from_bytes(hashlib.sha256(part.encode("utf-8")).digest()[:8], "big")


def stream(seed: int, *key: str | int) -> np.random.Generator:
    """The random stream for `key` (e.g. "day", plug-in name, day number) under `seed`."""
    sequence = np.random.SeedSequence(seed, spawn_key=tuple(_key_part(k) for k in key))
    return np.random.Generator(np.random.PCG64(sequence))
