"""Key figures for the made-up bike shop. The arithmetic is in expected.py."""

import pytest

from tests import expected


def test_summary_key_figures(mapped_grouped):
    summary = mapped_grouped["summary"]

    assert summary["Omsætning"] == pytest.approx(expected.REVENUE)
    assert summary["Dækningsbidrag"] == pytest.approx(expected.GROSS_PROFIT)
    assert summary["Resultat efter skat"] == pytest.approx(expected.RESULT)
    assert summary["Egenkapital"] == pytest.approx(expected.EQUITY, abs=0.01)
    assert summary["Gæld"] == pytest.approx(expected.DEBT)
    assert summary["Aktiver"] == pytest.approx(expected.ASSETS)


def test_contribution_margin(mapped_grouped):
    assert mapped_grouped["summary"]["Dækningsgrad"] == pytest.approx(expected.MARGIN)


def test_break_even_is_above_actual_revenue_for_loss_year(mapped_grouped):
    summary = mapped_grouped["summary"]

    assert summary["Nulpunktsomsætning"] == pytest.approx(expected.BREAK_EVEN)
    assert summary["Sikkerhedsmargin"] == pytest.approx(expected.SAFETY_MARGIN)
    # The business runs at a loss, so break-even MUST be above actual revenue.
    assert summary["Nulpunktsomsætning"] > summary["Omsætning"]
    assert summary["Sikkerhedsmargin"] < 0


def test_expense_groups_found_generically(mapped_grouped):
    groups = {group["name"]: group for group in mapped_grouped["expense_groups"]}

    assert groups["Lønninger"]["current_ytd"] == pytest.approx(expected.WAGES)
    assert groups["Direkte omkostninger"]["current_ytd"] == pytest.approx(expected.DIRECT_COSTS)
    assert groups["Administrationsomkostninger"]["current_ytd"] == pytest.approx(expected.ADMINISTRATION)

    # Signed amounts must be negative contributions (costs).
    assert groups["Lønninger"]["signed_current"] == pytest.approx(-expected.WAGES)


def test_expense_groups_exclude_result_and_balance_rows(mapped_grouped):
    names = {group["name"].lower() for group in mapped_grouped["expense_groups"]}

    assert not any("resultat" in name for name in names)
    assert not any("aktiver" in name or "passiver" in name for name in names)
    assert "nulkontrol" not in names


def test_comparison_uses_signed_result(mapped_grouped):
    result_item = next(
        item for item in mapped_grouped["comparison"]
        if item["name"] == "Resultat efter skat"
    )

    assert result_item["current_ytd"] == pytest.approx(expected.RESULT)
    # Last year was a profit - the sign must be kept, not dropped with abs().
    assert result_item["previous_ytd"] == pytest.approx(expected.PREVIOUS_RESULT)


def test_revenue_groups_are_positive(mapped_grouped):
    groups = mapped_grouped["revenue_groups"]

    assert groups, "revenue_groups must not be empty"
    assert groups[0]["name"] == expected.LARGEST_REVENUE_ACCOUNT
    assert groups[0]["current_ytd"] == pytest.approx(expected.LARGEST_REVENUE_AMOUNT)
