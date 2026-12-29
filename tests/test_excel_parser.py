"""Tests of the parser against the grouped and the flat export."""

from tests import expected


def test_grouped_export_finds_accounts_and_totals(parsed_grouped):
    assert len(parsed_grouped["accounts"]) == expected.ACCOUNT_ROWS
    assert len(parsed_grouped["totals"]) == expected.TOTAL_ROWS


def test_grouped_export_extracts_period(parsed_grouped):
    assert parsed_grouped["period"] == "01.04.26 - 30.06.26"


def test_grouped_export_maps_columns_by_header(parsed_grouped):
    columns = parsed_grouped["columns"]

    assert columns["current_period"]["index"] == 2
    assert columns["previous_period"]["index"] == 3
    assert columns["current_ytd"]["index"] == 4
    assert columns["previous_ytd"]["index"] == 5


def test_grouped_export_assigns_blocks(parsed_grouped):
    blocks = {account["name"]: account["block"] for account in parsed_grouped["accounts"]}

    assert blocks["Salg af cykler"] == "resultat"
    assert blocks["Pension"] == "resultat"
    assert blocks["Debitorer"] == "aktiver"
    assert blocks["Kreditorer"] == "passiver"


def test_grouped_export_reads_raw_signs_untouched(parsed_grouped):
    revenue = next(t for t in parsed_grouped["totals"] if t["name"].lower() == "omsætning i alt")

    # The parser must not change signs - the export is credit-negative.
    assert revenue["current_ytd"] == -expected.REVENUE


def test_grouped_export_sections(parsed_grouped):
    sections = {account["section"] for account in parsed_grouped["accounts"]}

    assert "Omsætning" in sections
    assert "Lønninger" in sections
    assert "Direkte omkostninger" in sections


def test_flat_export_parses_accounts_but_no_totals(parsed_flat):
    assert len(parsed_flat["accounts"]) == expected.ACCOUNT_ROWS
    assert len(parsed_flat["totals"]) == 0


def test_flat_export_still_maps_columns(parsed_flat):
    assert parsed_flat["columns"]["current_ytd"]["index"] == 4
    assert parsed_flat["period"] == "01.04.26 - 30.06.26"
