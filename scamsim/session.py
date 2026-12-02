"""Session signals (Phase 3 step 1): what the bank's app can see while a payment is being made.

Four signals, recorded only on payments a customer makes in an online or app session (P2P, RTP,
FedNow and wire payments sent by one of this bank's own customers or businesses):

- **on_call**: the phone was on an active call while paying (1 / 0);
- **remote_access**: a remote-access ("screen sharing") app was running (1 / 0);
- **confirm_s**: seconds spent on the final confirm screen;
- **pasted**: the payee's account details were pasted rather than typed (1 / 0).

Every other event has -1 (not applicable). The same rule decides which payments carry signals for
every plug-in, so whether a payment has them says nothing about who made it.

Scam victims are often coached on the phone, tech-support victims let the scammer in by
remote access, victims linger on the confirm screen and paste details the scammer sent. Genuine
customers do all of these too, less often (on the phone to a relative while paying, pasting an
invoice's details), so no signal settles it alone. The rates are assumptions in
calibration_targets.yaml (group `session`), proposed for Martins' approval on 2 Dec 2026.

Signals are drawn from their own random streams, so adding them changes no other random draw: every
Phase 2 calibration figure stays exactly as it was.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
import numpy.typing as npt

from scamsim.calibration import load_targets
from scamsim.events import EventBatch, EventType, Rail
from scamsim.randomness import stream
from scamsim.world import AccountKind, World

FloatArray = npt.NDArray[np.float64]
SESSION_RAILS = (int(Rail.P2P), int(Rail.RTP), int(Rail.FEDNOW), int(Rail.WIRE))
CONFIRM_SPREAD = 0.6  # log-normal sigma of seconds on the confirm screen
OUR_KINDS = (int(AccountKind.CUSTOMER), int(AccountKind.BUSINESS))


def _target(target_id: str) -> float:
    value = load_targets().get(target_id).value
    assert value is not None  # noqa: S101 - numeric assumptions
    return value


@dataclass(frozen=True)
class Profile:
    """Chances (and the median confirm time) for one kind of payer, as numbers or per row."""

    on_call: float | FloatArray
    remote_access: float | FloatArray
    confirm_median_s: float | FloatArray
    pasted: float | FloatArray


@dataclass(frozen=True)
class SessionSettings:
    on_call_genuine: float = field(default_factory=lambda: _target("session_on_call_genuine"))
    on_call_coached: float = field(default_factory=lambda: _target("session_on_call_scam_coached"))
    on_call_scam: float = field(default_factory=lambda: _target("session_on_call_scam_other"))
    remote_genuine: float = field(default_factory=lambda: _target("session_remote_access_genuine"))
    remote_tech_support: float = field(
        default_factory=lambda: _target("session_remote_access_tech_support")
    )
    remote_scam: float = field(default_factory=lambda: _target("session_remote_access_scam_other"))
    confirm_genuine_s: float = field(
        default_factory=lambda: _target("session_confirm_median_seconds_genuine")
    )
    confirm_scam_s: float = field(
        default_factory=lambda: _target("session_confirm_median_seconds_scam")
    )
    pasted_genuine: float = field(default_factory=lambda: _target("session_payee_pasted_genuine"))
    pasted_scam: float = field(default_factory=lambda: _target("session_payee_pasted_scam"))

    def genuine(self) -> Profile:
        return Profile(
            self.on_call_genuine, self.remote_genuine, self.confirm_genuine_s, self.pasted_genuine
        )

    def criminal(self) -> Profile:
        """A mule or an account-takeover criminal paying out: looks ordinary, but pastes the
        details they were given (no separate assumption: the scam pasting rate is reused)."""
        return replace(self.genuine(), pasted=self.pasted_scam)


SETTINGS = SessionSettings()


def session_rng(ctx: object, plugin: str) -> np.random.Generator:
    """A random stream used only for session signals, so no other draw in the run changes."""
    seed = ctx.world.config.seed  # type: ignore[attr-defined]
    when = getattr(ctx, "start", None)
    key = ctx.day if when is None else when  # type: ignore[attr-defined]
    return stream(seed, "session", plugin, int(key))


def has_session(batch: EventBatch, world: World) -> npt.NDArray[np.bool_]:
    """Payments this bank's own customers or businesses made online (one rule for every plug-in)."""
    pay = (batch.event_type == EventType.PAYMENT) & np.isin(batch.rail, SESSION_RAILS)
    out = np.zeros(len(batch), dtype=bool)
    rows = np.flatnonzero(pay)
    if len(rows):
        out[rows] = np.isin(world.accounts.kind(batch.account_id[rows]), OUR_KINDS)
    return out


def with_sessions(
    batch: EventBatch, world: World, rng: np.random.Generator, profile: Profile
) -> EventBatch:
    """The batch with the four session columns filled in for its session payments."""
    if len(batch) == 0:
        return batch
    rows = np.flatnonzero(has_session(batch, world))
    on_call = np.full(len(batch), -1, dtype=np.int8)
    remote = np.full(len(batch), -1, dtype=np.int8)
    confirm = np.full(len(batch), -1, dtype=np.int16)
    pasted = np.full(len(batch), -1, dtype=np.int8)
    if len(rows):

        def at(value: float | FloatArray) -> FloatArray:
            v = np.asarray(value, dtype=np.float64)
            return v[rows] if v.ndim else np.full(len(rows), float(v))

        n = len(rows)
        on_call[rows] = rng.random(n) < at(profile.on_call)
        remote[rows] = rng.random(n) < at(profile.remote_access)
        seconds = at(profile.confirm_median_s) * np.exp(CONFIRM_SPREAD * rng.standard_normal(n))
        confirm[rows] = np.clip(np.round(seconds), 1, 3_600).astype(np.int16)
        pasted[rows] = rng.random(n) < at(profile.pasted)
    return replace(batch, on_call=on_call, remote_access=remote, confirm_s=confirm, pasted=pasted)
