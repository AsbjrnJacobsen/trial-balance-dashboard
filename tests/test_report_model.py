"""The report model must tell the right story for a year with a loss."""

import pytest

from tests import expected


def test_assessment_mentions_loss(report_grouped):
    assert "underskud" in report_grouped["assessment"].lower()


def test_result_warning_is_obs(report_grouped):
    result_warning = next(w for w in report_grouped["warnings"] if w["area"] == "Resultat")
    assert result_warning["level"] == "OBS"


def test_equity_warning_is_ok_for_positive_equity(report_grouped):
    equity_warning = next(w for w in report_grouped["warnings"] if w["area"] == "Egenkapital")
    assert equity_warning["level"] == "OK"


def test_break_even_warning_is_obs(report_grouped):
    warning = next(w for w in report_grouped["warnings"] if w["area"] == "Nulpunktsomsætning")
    assert warning["level"] == "OBS"


def test_validation_is_included_and_ok(report_grouped):
    assert report_grouped["validation"]["ok"] is True
    assert len(report_grouped["validation"]["checks"]) == 4


def test_periods_extracted(report_grouped):
    periods = report_grouped["meta"]["periods"]

    assert periods["period"] == "01.04.26 - 30.06.26"
    assert periods["ytd"] == "01.01.26 - 30.06.26"
    assert periods["ytd_previous"] == "01.01.25 - 30.06.25"


def test_development_rows_keep_result_sign(report_grouped):
    result_row = next(r for r in report_grouped["development_rows"] if r["name"] == "Resultat efter skat")

    # From a profit of 107,000 to a loss of 61,235. An earlier version took
    # abs() of both and hid that the result had changed sign.
    assert result_row["current"] == pytest.approx(expected.RESULT)
    assert result_row["previous"] == pytest.approx(expected.PREVIOUS_RESULT)


def test_balance_rows_have_no_passiver_duplicate(report_grouped):
    names = [row["name"] for row in report_grouped["balance_rows"]]
    assert names == ["Aktiver", "Gæld", "Egenkapital"]


def test_meta_has_source_name_and_convention(report_grouped):
    meta = report_grouped["meta"]

    assert meta["source_name"] == "sample_grouped.xlsx"
    assert meta["sign_convention"]["convention"] == "credit_negative"
