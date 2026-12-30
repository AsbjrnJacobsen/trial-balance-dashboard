"""Files with missing or odd content must never give a figure that looks right.

Each test changes one thing in the generated export. Expected amounts come from
expected.py; new sums are shown next to the test.
"""

import copy
import itertools
import re

import pytest
from openpyxl import load_workbook

import main as main_module
from dashboard_generator import POSITIVE_COLOR, generate_dashboard
from excel_parser import parse_excel_file
from financial_mapper import build_financial_summary
from html_dashboard_generator import generate_html_dashboard
from main import run
from normalizer import UnsupportedFormatError, normalize_parsed_data
from report_model import build_report_model
from sample_trial_balance import write_grouped
from tests import expected
from validator import validate_normalized_data

PERIOD_PREVIOUS, YTD, YTD_PREVIOUS = 3, 4, 5  # column indexes in the export


@pytest.fixture
def edited_file(tmp_path):
    """Write the export after changing it with edit(rows by name)."""

    def _write(edit):
        source = write_grouped(tmp_path / "edited.xlsx")
        workbook = load_workbook(source)
        edit({row[1].value: row for row in workbook.active.iter_rows() if row[1].value})
        workbook.save(source)
        return source

    return _write


@pytest.fixture
def run_edited(edited_file, tmp_path):
    """Change the export, run it, and return the results."""

    def _run(edit, *options):
        source = edited_file(edit)
        exit_code = run([str(source), "--output-dir", str(tmp_path / "out"), *options])
        dashboards = tmp_path / "out" / "dashboards"
        html = (dashboards / "regnskab_dashboard.html").read_text(encoding="utf-8")
        return exit_code, html, load_workbook(dashboards / "regnskab_dashboard.xlsx")

    return _run


def _clear(row):
    for cell in row:
        cell.value = None


def _card(html, title):
    return re.search(rf'card-label">{title}</div>\s*<div class="card-value">([^<]*)<', html).group(1)


def _comparison(html, chart, name):
    """Status and the two amounts shown for one key figure in a comparison chart."""
    section = html[html.index(f"<h2>{chart}</h2>"):]
    group = section[section.index(f"<span>{name}</span>", section.index("comparison-chart")):]
    status = re.search(r'comparison-status \w+">([^<]*)<', group).group(1)
    return [status, *re.findall(r'bar-value">([^<]*)<', group)[:2]]


def _excel_row(workbook, sheet, name):
    return next(row for row in workbook[sheet].iter_rows(min_row=5, values_only=True) if row[0] == name)


def test_label_that_looks_like_a_formula_stays_text(run_edited):
    def edit(rows):
        for name, label in (("Salg af cykler", "=2+2"), ("Lønninger i alt", '=HYPERLINK("http://example.com") i alt')):
            rows[name][1].value = label
            rows[name][1].data_type = "s"

    _, _, workbook = run_edited(edit)

    cells = [cell for sheet in workbook for row in sheet.iter_rows() for cell in row]
    assert [cell.coordinate for cell in cells if cell.data_type == "f"] == []
    assert {"=2+2", '=HYPERLINK("http://example.com")'} <= {cell.value for cell in cells}


def test_missing_zero_check_is_reported_as_not_run(run_edited):
    exit_code, html, _ = run_edited(lambda rows: _clear(rows["Nulkontrol"]))

    assert exit_code == 2
    assert "alle tjek bestået" not in html
    assert "Kun delvist kontrolleret: 1 af 4" in html
    assert "Tallene er kontrolleret automatisk" not in html


def test_revenue_total_with_another_accepted_name_is_still_checked(run_edited):
    def rename(rows):
        rows["Omsætning i alt"][1].value = "Indtægter i alt"

    def rename_and_break(rows):
        rename(rows)
        rows["Dækningsbidrag"][YTD].value -= 1000

    assert run_edited(rename)[0] == 0
    assert run_edited(rename_and_break)[0] == 2


def test_missing_result_last_year_is_not_calculated_from_overlapping_totals(run_edited):
    # 500,000 gross profit - 550,000 direct costs - 393,000 fixed costs = -443,000,
    # which counts the direct costs twice. The real result was +107,000.
    def edit(rows):
        rows["RESULTAT EFTER SKAT"][YTD_PREVIOUS].value = None

    _, html, workbook = run_edited(edit)

    assert "-443.000 kr." not in html
    assert _comparison(html, "Udvikling ÅTD", "Resultat efter skat") == ["Ingen sammenligning", "-61.235 kr.", "-"]
    assert _excel_row(workbook, "Udvikling ÅTD", "Resultat efter skat")[1:4] == (expected.RESULT, None, None)


def test_result_before_tax_is_not_shown_as_result_after_tax(run_edited):
    def edit(rows):
        _clear(rows["RESULTAT EFTER SKAT"])
        _clear(rows["Periodens resultat efter skat"])

    exit_code, html, workbook = run_edited(edit)

    assert exit_code == 2  # the result check could not be run
    assert _card(html, "Resultat efter skat") == "-"
    assert _card(html, "Nulpunktsomsætning") == "-"
    assert _excel_row(workbook, "Kundeoverblik", "Resultat efter skat")[1] is None
    # The cost groups are still found.
    assert _excel_row(workbook, "Omkostninger", "Lønninger")[1] == expected.WAGES


def test_missing_period_value_is_not_shown_as_zero(run_edited):
    def edit(rows):
        rows["RESULTAT EFTER SKAT"][PERIOD_PREVIOUS].value = None

    _, html, workbook = run_edited(edit)

    assert _comparison(html, "Udvikling periode", "Resultat efter skat") == ["Ingen sammenligning", "-14.500 kr.", "-"]
    assert _excel_row(workbook, "Udvikling periode", "Resultat efter skat")[1:4] == (expected.PERIOD_RESULT, None, None)


def test_liabilities_total_must_match_assets(run_edited):
    # The export is credit-negative, so this makes the total 351,000 instead of 350,000.
    def edit(rows):
        rows["PASSIVER I ALT"][YTD].value -= 1000

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert "Passiver (351,000.00 kr.) matcher ikke aktiver (350,000.00 kr.)" in html


@pytest.mark.parametrize("columns", [[YTD], [2, PERIOD_PREVIOUS, YTD, YTD_PREVIOUS]])
def test_result_check_is_not_run_when_accounts_lack_amounts(columns, run_edited):
    # Wages stay 220,000: 220,000 + 11,000 pension - 11,000 refund. The last two
    # offset each other, so the sum is the same when both are blank.
    def edit(rows):
        rows["Løn, butik og værksted"][YTD].value = 220000
        rows["Pension"][YTD].value = 11000
        for name in ("Pension", "Lønrefusion"):
            for column in columns:
                rows[name][column].value = None

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert "Kun delvist kontrolleret: 1 af 4" in html
    assert "konto 2120" in html and "konto 2130" in html


def test_period_amounts_are_not_shown_as_year_to_date(tmp_path, capsys):
    # April-June has revenue of 460,000 and the year to date 900,001. Without the
    # year-to-date columns, all four checks passed on the quarter.
    source = write_grouped(tmp_path / "period.xlsx")
    workbook = load_workbook(source)
    sheet = workbook.active
    for merged in list(sheet.merged_cells.ranges):
        sheet.unmerge_cells(str(merged))
    sheet.delete_cols(YTD + 1, 2)
    workbook.save(source)

    assert run([str(source), "--output-dir", str(tmp_path / "out")]) == 1

    assert "År til dato" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_a_group_total_never_stands_in_for_the_total_debt(run_edited):
    # "Anden gæld i alt" (35,000) contains "gæld i alt".
    exit_code, html, _ = run_edited(lambda rows: _clear(rows["GÆLD I ALT"]))

    assert exit_code == 2
    assert "Ikke udført - beløb mangler for &#x27;Gæld i alt&#x27;" in html
    assert _card(html, "Gæld") == "-"


def test_empty_liabilities_total_is_reported_as_not_run(run_edited):
    def edit(rows):
        rows["PASSIVER I ALT"][YTD].value = None

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert "Kun delvist kontrolleret: 1 af 4" in html


def test_net_credit_on_direct_costs_keeps_its_sign(run_edited):
    # Last year ended with a net credit of 20,000, this year with a cost of 540,000.45. That is worse, not better.
    _, html, workbook = run_edited(_set("Direkte omkostninger i alt", YTD_PREVIOUS, -20000))

    assert _comparison(html, "Udvikling ÅTD", "Direkte omkostninger") == ["Forværret", "540.000 kr.", "-20.000 kr."]
    assert _excel_row(workbook, "Udvikling ÅTD", "Direkte omkostninger")[1:4] == (540000.45, -20000, 560000.45)


def test_output_never_overwrites_the_input(tmp_path, capsys):
    source = write_grouped(tmp_path / "dashboards" / "regnskab_dashboard.xlsx")
    before = source.read_bytes()

    assert run([str(source), "--output-dir", str(tmp_path)]) == 1

    assert "overskrive inputfilen" in capsys.readouterr().err
    assert source.read_bytes() == before


def test_missing_direct_costs_are_not_read_as_zero(run_edited):
    # With direct costs read as 0, break-even would be 421,235.20 + 540,000.45 =
    # 961,235.65 instead of 1,053,088.00.
    def edit(rows):
        _clear(rows["Direkte omkostninger i alt"])
        _clear(rows["Dækningsbidrag"])

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert _card(html, "Omsætning") == "900.001 kr."
    for title in ("Dækningsbidrag", "Dækningsgrad", "Nulpunktsomsætning", "Sikkerhedsmargin"):
        assert _card(html, title) == "-", title


def test_gross_profit_in_the_file_is_used_without_direct_costs(run_edited):
    _, html, _ = run_edited(lambda rows: _clear(rows["Direkte omkostninger i alt"]))

    assert _card(html, "Dækningsbidrag") == "360.000 kr."
    assert _card(html, "Nulpunktsomsætning") == "1.053.088 kr."


def _amounts_as_text(style):
    def edit(rows):
        for row in rows.values():
            for cell in row[2:6]:
                if isinstance(cell.value, (int, float)):
                    cell.value = style(cell.value)

    return edit


def test_amounts_stored_as_danish_text_give_the_same_figures(run_edited):
    danish = _amounts_as_text(lambda v: f"{v:,.2f}".translate(str.maketrans(",.", ".,")))

    exit_code, html, _ = run_edited(danish)

    assert exit_code == 0
    assert (exit_code, html) == run_edited(lambda rows: None)[:2]


def test_amounts_with_a_decimal_point_are_not_read_100_times_too_large(edited_file, tmp_path, capsys):
    source = edited_file(_amounts_as_text(lambda v: f"{v:.2f}"))

    assert run([str(source), "--output-dir", str(tmp_path / "out")]) == 1

    assert "Ugyldigt beløb '-300000.00'" in capsys.readouterr().err


def test_a_second_pair_of_columns_is_not_taken_for_year_to_date(edited_file, tmp_path, capsys):
    def edit(rows):
        sheet = rows["Navn"][0].parent
        sheet["C5"].value = sheet["E5"].value = None  # "Perioden" and "År til dato"

    assert run([str(edited_file(edit)), "--output-dir", str(tmp_path / "out")]) == 1

    assert "År til dato" in capsys.readouterr().err


def test_liabilities_total_without_any_amounts_is_still_a_missing_total(run_edited):
    def edit(rows):
        for cell in rows["PASSIVER I ALT"][2:6]:
            cell.value = None

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert "Ikke udført - beløb mangler for &#x27;Passiver i alt&#x27;" in html


def test_result_in_the_equity_is_not_used_as_the_result_of_the_year(run_edited):
    # "Periodens resultat efter skat" under equity has the same amount, so the check passed.
    exit_code, html, _ = run_edited(lambda rows: _clear(rows["RESULTAT EFTER SKAT"]))

    assert exit_code == 2
    assert "beløb mangler for &#x27;Resultat efter skat&#x27;" in html


def test_an_account_with_a_short_number_does_not_disappear(edited_file, tmp_path, capsys):
    def renumber(number):
        def edit(rows):
            rows["Debitorer"][0].value = number

        return run([str(edited_file(edit)), "--output-dir", str(tmp_path / "out")])

    assert renumber(42) == 0
    workbook = load_workbook(tmp_path / "out" / "dashboards" / "regnskab_dashboard.xlsx")
    assert any("Debitorer" in row for row in workbook["Kontolinjer"].iter_rows(values_only=True))

    assert renumber("43-A") == 1  # not a number, so it is refused instead of left out
    assert "kontonummeret '43-A'" in capsys.readouterr().err


@pytest.fixture
def refused(edited_file, tmp_path, capsys):
    """Change the export and run it. It must be refused without any output. Returns the error text."""

    def _run(edit):
        assert run([str(edited_file(edit)), "--output-dir", str(tmp_path / "out")]) == 1
        assert not (tmp_path / "out").exists()
        return capsys.readouterr().err

    return _run


def _set(name, column, value):
    def edit(rows):
        rows[name][column].value = value

    return edit


def test_two_pairs_of_year_to_date_columns_are_refused(refused):
    # The first pair was used: revenue 460,000 (the quarter) instead of 900,001, with all checks passed.
    err = refused(lambda rows: rows["Navn"][0].parent.__setitem__("C5", "År til dato"))

    assert "kolonne C og E" in err


def test_budget_columns_are_not_read_as_actual_figures(run_edited):
    def edit(rows):
        sheet = rows["Navn"][0].parent
        sheet["C5"].value = "Budget år til dato"

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 0
    assert _card(html, "Omsætning") == "900.001 kr."


def test_a_forecast_is_not_read_as_actual_figures(refused):
    def edit(rows):
        sheet = rows["Navn"][0].parent
        sheet["C5"].value, sheet["E5"].value = "Prognose år til dato", "Budget år til dato"

    assert "kolonnerne gættes ikke" in refused(edit)


def _new_page(rows):
    """Repeat the two heading rows above "Debitorer". Returns the second one."""
    sheet = rows["Debitorer"][0].parent
    sheet.insert_rows(rows["Debitorer"][0].row, 2)
    first = rows["Debitorer"][0].row - 2
    for column, text in {2: "Side 2", 3: "Perioden", 5: "År til dato"}.items():
        sheet.cell(first, column).value = text
    for column in range(1, 8):
        sheet.cell(first + 1, column).value = sheet.cell(6, column).value
    return sheet[first + 1]


def test_headings_repeated_on_a_new_page_are_skipped(run_edited):
    exit_code, html, _ = run_edited(_new_page)

    assert exit_code == 0
    assert _card(html, "Omsætning") == "900.001 kr."


def test_other_headings_on_a_new_page_are_refused(refused):
    assert "andre overskrifter" in refused(lambda rows: setattr(_new_page(rows)[5], "value", "Budget"))


def _alternative_investment(number):
    def edit(rows):
        rows["Debitorer"][0].value, rows["Debitorer"][1].value = number, "Investering i alternative aktiver"

    return edit


def test_i_alt_inside_a_word_is_not_a_total(run_edited):
    exit_code, _, workbook = run_edited(_alternative_investment(42))

    assert exit_code == 0
    assert any(row[3] == "Investering i alternative aktiver" for row in workbook["Kontolinjer"].iter_rows(values_only=True))


def test_an_unreadable_number_is_refused_also_when_the_name_looks_like_a_total(refused):
    assert "'ABC'" in refused(_alternative_investment("ABC"))


@pytest.mark.parametrize("column, value, message", [
    (0, "ABC", "kontonummeret 'ABC'"),
    (0, -4320, "kontonummeret '-4320'"),
    (1, None, "kontonavn"),
])
def test_an_account_that_cannot_be_read_is_never_left_out(column, value, message, refused):
    # All four checks compare totals, so they passed without the account.
    assert message in refused(_set("Debitorer", column, value))


def test_a_row_without_an_account_number_is_mentioned(run_edited, capsys):
    # It can be an account or a subtotal with an unknown name, so the file is still read.
    assert run_edited(_set("Debitorer", 0, None))[0] == 0

    assert "'Debitorer' har beløb, men intet kontonummer" in capsys.readouterr().err

    def without_a_name(rows):
        rows["Debitorer"][0].value = rows["Debitorer"][1].value = None

    assert run_edited(without_a_name)[0] == 0
    assert "Række 85 (uden navn) har beløb" in capsys.readouterr().err


def test_a_short_account_number_without_amounts_is_a_gap_and_not_a_heading(run_edited):
    def edit(rows):
        rows["Pension"][0].value = 21
        for cell in rows["Pension"][2:6]:
            cell.value = None

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert "konto 21" in html


@pytest.mark.parametrize("text", ["220000 kr.", "(220000)", "22 0000", "220\n000", "1.220 000", "#REF!", "ukendt"])
def test_text_that_is_not_an_amount_is_not_read_as_missing(text, refused):
    # The wages are in none of the four checks, so they passed.
    assert f"Ugyldigt beløb '{text}'" in refused(_set("Lønninger i alt", YTD, text))


@pytest.mark.parametrize("text", ["220 000", "220.000,00", " 220000 "])
def test_amounts_with_grouped_thousands_are_read(text, run_edited):
    exit_code, html, _ = run_edited(_set("Lønninger i alt", YTD, text))

    assert (exit_code, html) == run_edited(lambda rows: None)[:2]


@pytest.mark.parametrize("text", ["-", " ", "\xa0"])
def test_a_dash_or_a_space_is_a_missing_amount(text, run_edited):
    exit_code, html, _ = run_edited(_set("PASSIVER I ALT", YTD, text))

    assert exit_code == 2
    assert "Kun delvist kontrolleret: 1 af 4" in html


def test_no_good_news_when_a_check_failed(run_edited):
    # The accounts still give a loss of 61,234.90, so the result check fails.
    def edit(rows):
        rows["RESULTAT EFTER SKAT"][YTD].value *= -1

    exit_code, html, workbook = run_edited(edit)

    assert exit_code == 2
    assert "Tallene er usikre" in html
    assert "Virksomheden tjener penge" not in html
    assert "Virksomheden har overskud" not in html
    assert ">OK<" not in html
    texts = [str(cell) for name in ("Kundeoverblik", "OBS-punkter")
             for row in workbook[name].iter_rows(values_only=True) for cell in row if cell]
    assert "OK" not in texts
    assert not any("har overskud" in text for text in texts)
    assert "1 af 4 kontroltjek fejlede" in str(workbook["Kundeoverblik"]["A3"].value)

    # Nor in the colours, the comparisons with last year and the text under the charts.
    body = html.split("</style>")[1]
    assert not re.search(r'class="([^"]* )?(good|positive)[ "]', body)
    assert "Forbedret" not in body and "har tjent" not in body and "over den beregnede" not in body
    # In "Omsætning" green is the colour of a category.
    cells = [cell for sheet in workbook if sheet.title != "Omsætning" for row in sheet.iter_rows() for cell in row]
    assert not any(cell.value == "Forbedret" or cell.fill.fgColor.rgb == f"00{POSITIVE_COLOR}" for cell in cells)


def test_checks_that_could_not_be_run_are_not_called_failed(parsed_grouped):
    data = normalize_parsed_data(parsed_grouped)
    checks = [{"name": f"Check {number}", "ok": None, "detail": ""} for number in range(4)]
    report = build_report_model(data, build_financial_summary(data), checks)

    texts = [report["validation"]["headline"], report["assessment"], *(w["message"] for w in report["warnings"])]
    assert not any("fejlede" in text for text in texts), texts
    assert "Ingen af de 4 kontroltjek kunne udføres" in report["validation"]["headline"]
    assert not any(warning["level"] == "OK" for warning in report["warnings"])


def test_excel_says_whether_the_figures_were_checked(run_edited):
    assert "Alle 4 kontroltjek er bestået" in run_edited(lambda rows: None)[2]["Kundeoverblik"]["A3"].value

    _, _, workbook = run_edited(lambda rows: _clear(rows["Nulkontrol"]))
    assert "1 af 4 kontroltjek kunne ikke udføres" in workbook["Kundeoverblik"]["A3"].value


def test_excel_and_the_page_give_the_same_warnings(run_edited):
    _, html, workbook = run_edited(lambda rows: None)

    rows = list(workbook["OBS-punkter"].iter_rows(min_row=5, values_only=True))
    assert len(rows) == html.count('<span class="badge')
    assert all(row[2] in html for row in rows)


@pytest.mark.parametrize("headings", [["PASSIVER"], ["AKTIVER", "PASSIVER"], ["RESULTATOPGØRELSE", "AKTIVER", "PASSIVER"]])
def test_result_in_the_equity_is_not_used_when_headings_are_missing(headings, run_edited):
    def edit(rows):
        for name in ["RESULTAT EFTER SKAT", *headings]:
            _clear(rows[name])

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert _card(html, "Resultat efter skat") == "-"


@pytest.mark.parametrize("missing", [
    ["AKTIVER"],
    ["PASSIVER"],
    ["RESULTATOPGØRELSE", "RESULTAT EFTER SKAT", "Resultat før skat"],
])
def test_signs_are_right_without_a_heading_or_the_result(missing, run_edited):
    exit_code, html, workbook = run_edited(lambda rows: [_clear(rows[name]) for name in missing])

    assert _card(html, "Omsætning") == "900.001 kr."
    accounts = {row[3]: row for row in workbook["Kontolinjer"].iter_rows(values_only=True)}
    assert 42500.10 in accounts["Debitorer"] and 620000 in accounts["Salg af cykler"]
    assert 130000 in accounts["Overført resultat primo"]


@pytest.mark.parametrize("missing", [
    ["AKTIVER", "RESULTAT EFTER SKAT", "Resultat før skat"],
    ["PASSIVER", "AKTIVER I ALT"],  # the negative equity was shown as a positive one
])
def test_a_file_where_the_assets_cannot_be_found_is_refused(missing, refused):
    assert "Fortegnene" in refused(lambda rows: [_clear(rows[name]) for name in missing])


def test_missing_rows_never_turn_a_sign(edited_file):
    """Every combination of the rows that show where a block starts or ends."""
    def read(missing):
        data = normalize_parsed_data(parse_excel_file(edited_file(lambda rows: [_clear(rows[name]) for name in missing])))
        summary = build_report_model(data, build_financial_summary(data))["summary"]
        return summary, {account["account_no"]: account["current_ytd"] for account in data["accounts"]}

    names = ["RESULTATOPGØRELSE", "AKTIVER", "AKTIVER I ALT", "PASSIVER", "RESULTAT EFTER SKAT"]
    right_summary, right_accounts = read([])
    for count in range(1, len(names) + 1):
        for missing in itertools.combinations(names, count):
            try:
                summary, accounts = read(missing)
            except UnsupportedFormatError:
                continue
            assert accounts == right_accounts, missing
            assert all(value in (None, right_summary[name]) for name, value in summary.items()), missing


@pytest.mark.parametrize("text", ["NaN", "inf"])
def test_amount_that_is_not_a_finite_number_is_rejected(text, edited_file, tmp_path, capsys):
    def edit(rows):
        rows["PASSIVER I ALT"][YTD].value = text

    source = edited_file(edit)
    row_number = next(
        row[0].row for row in load_workbook(source).active.iter_rows() if row[1].value == "PASSIVER I ALT"
    )

    assert run([str(source), "--output-dir", str(tmp_path / "out")]) == 1

    err = capsys.readouterr().err
    assert f"række {row_number}, kolonne E" in err
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("labels", [[None] * 6, ["Nr.", "Navn", "A", "B", "C", "D"]])
def test_columns_are_never_guessed_from_their_position(labels, edited_file, tmp_path, capsys):
    def edit(rows):
        for cell, label in zip(rows["Navn"], labels):
            cell.value = label

    assert run([str(edited_file(edit)), "--output-dir", str(tmp_path / "out")]) == 1

    assert "overskriftsrække" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_raw_dump_is_only_written_on_request(run_edited, tmp_path):
    dump = tmp_path / "out" / "parsed_data.json"

    run_edited(lambda rows: None)
    assert not dump.exists()

    run_edited(lambda rows: None, "--save-parsed")
    assert dump.exists()


def test_error_text_does_not_ask_for_the_real_accounts(grouped_file, tmp_path, capsys, monkeypatch):
    def fail(*_args):
        raise RuntimeError("boom")

    monkeypatch.setattr(main_module, "build_financial_summary", fail)

    assert run([str(grouped_file), "--output-dir", str(tmp_path)]) == 1

    err = capsys.readouterr().err
    assert "opdigtede tal" in err
    assert "sammen med filen" not in err


def _figures(report):
    """Every amount in the report model, by name."""
    figures = {("summary", name): value for name, value in report["summary"].items()}
    for table in ("development_rows", "period_rows", "expense_groups", "other_income_groups"):
        for row in report[table]:
            for key, value in row.items():
                if key != "name":
                    figures[(table, row["name"], key)] = value
    return figures


@pytest.mark.parametrize("column", ["current_period", "previous_period", "current_ytd", "previous_ytd"])
def test_a_missing_total_never_changes_another_figure(column, parsed_grouped, report_grouped, tmp_path):
    """Blank one total at a time: each figure is either unchanged or missing."""
    complete = _figures(report_grouped)

    for index, total in enumerate(parsed_grouped["totals"]):
        parsed = copy.deepcopy(parsed_grouped)
        parsed["totals"][index][column] = None

        normalized = normalize_parsed_data(parsed)
        mapped = build_financial_summary(normalized)
        report = build_report_model(normalized, mapped, validate_normalized_data(normalized))

        for name, value in _figures(report).items():
            assert value is None or value == pytest.approx(complete[name]), (total["name"], name)

        generate_html_dashboard(report, tmp_path / "dashboard.html")
        if column.endswith("ytd"):  # the slowest step
            generate_dashboard(normalized, mapped, report, tmp_path / "dashboard.xlsx")


def test_no_figure_is_called_good_or_bad_when_a_check_fails(run_edited):
    # Without its minus sign the equity is read as negative, and the balance no longer adds up.
    def edit(rows):
        rows["EGENKAPITAL I ALT"][YTD].value = abs(rows["EGENKAPITAL I ALT"][YTD].value)

    exit_code, html, workbook = run_edited(edit)
    cells = [str(cell.value) for sheet in workbook for row in sheet.iter_rows() for cell in row if cell.value]

    assert exit_code == 2
    assert "matcher ikke gæld + egenkapital" in html
    for text in (html, " ".join(cells)):
        assert "Egenkapitalen er negativ" not in text
        assert "Virksomheden har underskud" not in text
        assert "ligger under den beregnede nulpunktsomsætning" not in text


@pytest.mark.parametrize("headings", [("AKTIVER",), ("AKTIVER", "PASSIVER")])
def test_a_missing_heading_does_not_put_the_assets_in_the_result(run_edited, headings):
    # Every amount is right, so every check must pass.
    exit_code, html, _ = run_edited(lambda rows: [_clear(rows[name]) for name in headings])

    assert exit_code == 0
    assert _card(html, "Egenkapital") == _card(run_edited(lambda rows: None)[1], "Egenkapital")


def test_an_empty_liabilities_total_does_not_hide_that_the_balance_is_wrong(run_edited):
    def edit(rows):
        rows["PASSIVER I ALT"][YTD].value = None
        rows["GÆLD I ALT"][YTD].value *= 2

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert "matcher ikke gæld + egenkapital" in html


def test_the_zero_check_does_not_call_a_small_difference_zero(run_edited, capsys):
    def edit(rows):
        rows["Nulkontrol"][YTD].value = 0.75

    exit_code, _, _ = run_edited(edit)
    text = capsys.readouterr().out

    assert exit_code == 0
    assert "nulkontrol er 0." not in text
    assert "nulkontrol afviger 0.75 kr. fra 0" in text


def test_the_zero_check_does_not_report_a_difference_of_zero(run_edited, capsys):
    def edit(rows):
        rows["Nulkontrol"][YTD].value = 0.004  # less than one øre, as Excel can store it

    run_edited(edit)

    assert "nulkontrol er 0." in capsys.readouterr().out


@pytest.mark.parametrize("before_row", ["Resultat før afskrivninger", "Resultat før skat"])
def test_a_total_of_other_totals_is_not_a_cost_group_of_its_own(tmp_path, before_row):
    # "Omkostninger i alt" adds up groups that are already in the list. Counted too, every cost appears twice.
    def groups(add):
        source = write_grouped(tmp_path / f"extra_{add}.xlsx")
        workbook = load_workbook(source)
        sheet = workbook.active
        rows = [row for row in sheet.iter_rows() if row[1].value]
        end = next(row[0].row for row in rows if row[1].value == before_row)
        revenue = next(row[0].row for row in rows if row[1].value == "Omsætning i alt")
        totals = [row for row in rows if revenue < row[0].row < end and str(row[1].value).endswith("i alt")]
        amounts = [round(sum(row[column].value or 0 for row in totals), 2) for column in range(2, 6)]
        if add:
            sheet.insert_rows(end)
            for column, value in enumerate(["Omkostninger i alt", *amounts], start=2):
                sheet.cell(end, column).value = value
            workbook.save(source)
        summary = build_financial_summary(normalize_parsed_data(parse_excel_file(source)))
        return summary["expense_groups"], summary["other_income_groups"]

    assert groups(add=True) == groups(add=False)


def _totals_only(*rows):
    """The cost groups in a file that lists totals and no accounts. Amounts: this year and last year."""
    amounts = [("Omsætning i alt", 1000, 1000), *rows, ("RESULTAT EFTER SKAT", 1, 1), ("AKTIVER I ALT", 1, 1)]
    totals = [
        {"row": number, "name": name, "block": "aktiver" if name.startswith("AKTIVER") else "resultat",
         "current_ytd": current, "previous_ytd": previous, "current_period": None, "previous_period": None}
        for number, (name, current, previous) in enumerate(amounts, start=1)
    ]
    summary = build_financial_summary({"totals": totals, "accounts": []})
    return sorted(group["name"] for group in summary["expense_groups"])


@pytest.mark.parametrize("rows, expected_groups", [
    # The same amount this year by chance. Last year shows that rent is not a total of the wages.
    ([("Løn i alt", -100, -80), ("Husleje i alt", -100, -120)], ["Husleje", "Løn"]),
    # The cost total skips the interest income between the two groups.
    ([("Løn i alt", -100, -80), ("Renteindtægter i alt", 10, 5), ("Husleje i alt", -50, -40),
      ("Omkostninger i alt", -150, -120)], ["Husleje", "Løn"]),
    # Nothing this year, but last year would be shown twice.
    ([("Løn i alt", 0, -80), ("Husleje i alt", 0, -40), ("Omkostninger i alt", 0, -120)], ["Husleje", "Løn"]),
])
def test_only_a_total_of_the_groups_above_it_is_left_out(rows, expected_groups):
    assert _totals_only(*rows) == expected_groups


def test_a_missing_asset_amount_does_not_hide_that_the_balance_is_wrong(run_edited):
    def edit(rows):
        rows["AKTIVER I ALT"][YTD].value = None
        rows["GÆLD I ALT"][YTD].value *= 2

    exit_code, html, _ = run_edited(edit)

    assert exit_code == 2
    assert "matcher ikke gæld + egenkapital" in html


def test_assets_without_a_heading_and_a_total_are_not_counted_in_the_result():
    # Natural signs. Nothing tells where the result ends, so the check must not give a figure.
    def row(number, name, amount, block="resultat"):
        return {"row": number, "name": name, "account_no": str(number), "block": block, "current_ytd": amount,
                "previous_ytd": None, "current_period": None, "previous_period": None}

    normalized = normalize_parsed_data({
        "totals": [row(2, "Omsætning i alt", 100), row(5, "RESULTAT EFTER SKAT", 60)],
        "accounts": [row(1, "Salg", 100), row(3, "Løn", -40), row(6, "Bank", 20)],
    })
    check = validate_normalized_data(normalized)[3]
    assert (check["name"], check["ok"]) == ("Resultat-efterregning", None)
