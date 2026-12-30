"""Sign normalisation: the reason the dashboard can be trusted.

The sample file is a credit-negative export where the business really has a
LOSS of 61,234.90 kr. and POSITIVE equity of 108,765.10 kr. Read without
turning the signs, both come out the wrong way round.
"""

import pytest

from tests import expected
from normalizer import (
    normalize_parsed_data,
    detect_sign_convention,
    UnsupportedFormatError,
    CONVENTION_CREDIT_NEGATIVE,
    CONVENTION_NATURAL,
)


def _total(normalized, name):
    return next(t for t in normalized["totals"] if t["name"].lower() == name.lower())


def test_detects_credit_negative_convention(parsed_grouped):
    convention, _reason = detect_sign_convention(parsed_grouped)
    assert convention == CONVENTION_CREDIT_NEGATIVE


def test_revenue_becomes_positive(normalized_grouped):
    revenue = _total(normalized_grouped, "omsætning i alt")
    assert revenue["current_ytd"] == pytest.approx(expected.REVENUE)


def test_loss_is_negative_after_normalization(normalized_grouped):
    result = _total(normalized_grouped, "RESULTAT EFTER SKAT")
    # The raw value is +61,234.90 (credit-negative = loss). After
    # normalisation a loss must be negative.
    assert result["current_ytd"] == pytest.approx(expected.RESULT)


def test_equity_is_positive_after_normalization(normalized_grouped):
    equity = _total(normalized_grouped, "EGENKAPITAL I ALT")
    assert equity["current_ytd"] == pytest.approx(expected.EQUITY, abs=0.01)


def test_debt_is_positive_after_normalization(normalized_grouped):
    debt = _total(normalized_grouped, "GÆLD I ALT")
    assert debt["current_ytd"] == pytest.approx(expected.DEBT)


def test_assets_keep_sign(normalized_grouped):
    assets = _total(normalized_grouped, "AKTIVER I ALT")
    assert assets["current_ytd"] == pytest.approx(expected.ASSETS)


def test_costs_become_negative_contributions(normalized_grouped):
    wages = _total(normalized_grouped, "Lønninger i alt")
    assert wages["current_ytd"] == pytest.approx(-expected.WAGES)


def test_flat_export_is_rejected(parsed_flat):
    with pytest.raises(UnsupportedFormatError):
        normalize_parsed_data(parsed_flat)


@pytest.mark.parametrize("revenue, liabilities, message", [
    (None, None, "kan ikke afgøres"),
    (-1000.0, 500.0, "hver sin retning"),
])
def test_signs_are_never_guessed(revenue, liabilities, message):
    parsed = {"accounts": [], "totals": [
        {"row": 5, "name": "Omsætning i alt", "block": "resultat", "current_ytd": revenue},
        {"row": 9, "name": "AKTIVER I ALT", "block": "aktiver", "current_ytd": 500.0},
        {"row": 20, "name": "PASSIVER I ALT", "block": "passiver", "current_ytd": liabilities},
    ]}

    with pytest.raises(UnsupportedFormatError, match=message):
        normalize_parsed_data(parsed)


def test_natural_convention_is_left_untouched():
    parsed = {
        "totals": [
            {"row": 5, "name": "Omsætning i alt", "block": "resultat",
             "current_period": 100.0, "previous_period": 90.0,
             "current_ytd": 1000.0, "previous_ytd": 900.0},
        ],
        "accounts": [],
    }

    normalized = normalize_parsed_data(parsed)

    assert normalized["sign_convention"]["convention"] == CONVENTION_NATURAL
    assert normalized["totals"][0]["current_ytd"] == 1000.0
