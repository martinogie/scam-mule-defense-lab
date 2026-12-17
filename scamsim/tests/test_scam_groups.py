"""Phase 4 step 1: the bank's scam-group rule and the types victims name in reports."""

from __future__ import annotations

import numpy as np

from scamsim.events import SCAM_TYPES, Claim, EventBatch, EventType, Rail
from scamsim.scam_groups import (
    GROUP_OF_TYPE,
    IMPERSONATION,
    INVESTMENT_ROMANCE,
    PURCHASE_JOB_INVOICE,
    predict_group,
    reported_types,
)
from scamsim.scams import TYPES


def test_every_scam_type_has_a_group_and_the_count_matches() -> None:
    assert set(GROUP_OF_TYPE) == {t.id for t in TYPES}
    assert len(TYPES) == SCAM_TYPES


def test_the_rule_exactly_as_approved() -> None:
    #            on_call, remote, prior, cents
    cases = [
        ((1, 0, 0, 10_000), IMPERSONATION),  # on a call
        ((0, 1, 5, 900_000), IMPERSONATION),  # remote access beats everything else
        ((-1, -1, 1, 10_000), INVESTMENT_ROMANCE),  # paid this payee before ("not recorded" = no)
        ((0, 0, 0, 500_000), INVESTMENT_ROMANCE),  # $5,000 or more
        ((0, 0, 0, 499_999), PURCHASE_JOB_INVOICE),
        ((-1, -1, 0, 100), PURCHASE_JOB_INVOICE),
    ]
    for (call, remote, prior, cents), want in cases:
        assert predict_group(call, remote, prior, cents)[()] == want
    many = predict_group([1, 0, 0], [0, 0, 0], [0, 2, 0], [100, 100, 100])
    assert many.tolist() == [IMPERSONATION, INVESTMENT_ROMANCE, PURCHASE_JOB_INVOICE]


def test_reported_types_are_wrong_at_the_set_rate_and_never_wrong_by_accident() -> None:
    rng = np.random.default_rng(0)
    true = rng.integers(0, len(TYPES), size=50_000)
    named = reported_types(true, 0.1, rng)
    assert abs((named != true).mean() - 0.1) < 0.01
    assert named.min() >= 0
    assert named.max() < len(TYPES)
    assert (reported_types(true, 0.0, rng) == true).all()


def test_the_event_checks_want_a_type_on_scam_reports_only() -> None:
    def one(claim: int, reported: int, kind: EventType = EventType.REPORT) -> list[str]:
        b = EventBatch.of(
            ts=[10],
            event_type=[int(kind)],
            account_id=[1],
            counterparty_id=[2],
            amount_cents=[500],
            rail=[int(Rail.WIRE)],
            claim=[claim],
            reported_type=[reported],
        )
        return b.problems(0)

    assert one(int(Claim.SCAM), 3) == []
    assert "scam report without a valid reported scam type" in one(int(Claim.SCAM), -1)
    assert "a reported scam type on an event that isn't a scam report" in one(
        int(Claim.UNAUTHORISED), 3
    )
