"""Keyword rules: explainable guesses that follow the taxonomy's tie-break order."""

from __future__ import annotations

import pytest

from intel.rules import SIGNALS, TYPE_PRIORITY, UNKNOWN, classify
from intel.taxonomy import load_taxonomy

TAX = load_taxonomy()


def test_every_signal_group_for_a_type_is_a_real_taxonomy_type() -> None:
    assert set(TYPE_PRIORITY) <= set(TAX.ids)
    # Every taxonomy type can be produced by the rules (not_a_scam and unauthorised_fraud have
    # their own steps; the rest via TYPE_PRIORITY).
    reachable = set(TYPE_PRIORITY) | {"unauthorised_fraud", "not_a_scam"}
    assert reachable == set(TAX.ids)


@pytest.mark.parametrize(
    "example",
    [ex for tb in TAX.tie_breaks for ex in tb.examples],
    ids=lambda ex: ex.label,
)
def test_every_worked_example_in_the_taxonomy_is_classified_correctly(example: object) -> None:
    assert classify(example.story).scam_type == example.label  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("story", "expected"),
    [
        # Regulation E line: who pressed send.
        ("Someone called from my bank, I gave him the verification code and he then transferred "
         "$900 out of my account.", "unauthorised_fraud"),
        ("My debit card was stolen and there were charges I did not make.", "unauthorised_fraud"),
        ("A man posing as my bank's fraud department told me to move my savings to a safe account "
         "and I transferred $8,000.", "impersonation_bank"),
        # The lie that got the money.
        ("I met him on a dating app and he showed me a crypto trading platform; I invested "
         "$20,000 and could not withdraw my profits without paying a tax.", "investment"),
        ("A caller claiming to be from the IRS said there was a warrant and I paid with gift "
         "cards.", "impersonation_government"),
        ("Our supplier's email had new bank details on the invoice and we wired the payment.",
         "invoice_redirection_bec"),
        ("A pop-up said my computer was infected and the tech support agent asked for remote "
         "access.", "tech_support"),
        ("I bought a puppy on Facebook Marketplace and never received it.",
         "purchase_non_delivery"),
        ("A recruiter offered me a work from home job and sent a check to buy equipment.", "job"),
        ("They said I won the lottery but had to pay fees first, I sent the money and it was a "
         "scam.", "other_scam"),
        ("I was charged overdraft fees twice this month and customer service won't help.",
         "not_a_scam"),
        ("The app was slow yesterday.", UNKNOWN),
    ],
)  # fmt: skip
def test_typical_stories(story: str, expected: str) -> None:
    assert classify(story).scam_type == expected


def test_a_scam_word_alone_is_not_enough_for_not_a_scam() -> None:
    assert classify("This overdraft fee is a scam.").scam_type == UNKNOWN


def test_scam_the_customer_paid_with_no_named_type_is_other_scam() -> None:
    assert classify("It was a scam and I sent them $300.").scam_type == "other_scam"


def test_unauthorised_signal_alongside_an_impersonation_is_not_called_unauthorised() -> None:
    """If an impersonator talked the customer into it, the customer pressed send: a scam."""
    story = (
        "Someone posing as my bank said there were unauthorized charges, so I sent $500 to fix it."
    )
    assert classify(story).scam_type == "impersonation_bank"


def test_unauthorised_after_the_type_checks_when_customer_also_sent_money() -> None:
    story = "There were unauthorized transactions and I sent a message to the bank."
    assert classify(story).scam_type == "unauthorised_fraud"


def test_mule_recruitment_is_flagged_separately_from_the_type() -> None:
    story = (
        "The recruiter said my job was to receive payments into my account and forward the money "
        "to their supplier."
    )
    guess = classify(story)
    assert guess.scam_type == "job"
    assert guess.mule_recruitment is True
    assert classify("I bought shoes online and never received them.").mule_recruitment is False


def test_guesses_explain_themselves() -> None:
    guess = classify(
        "A caller claiming to be from my bank told me to move money to a safe account."
    )
    assert "impersonation_bank" in guess.signals
    assert "impersonation_bank" in guess.reason


def test_signal_patterns_compile_and_ignore_case() -> None:
    assert all(p.flags & 2 for p in SIGNALS.values())  # re.IGNORECASE
    assert classify("I MET HIM ON A DATING APP").scam_type == "romance"
