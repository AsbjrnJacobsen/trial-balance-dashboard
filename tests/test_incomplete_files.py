"""Files with missing or odd content must never give a figure that looks right.

Each test changes one thing in the generated export. Expected amounts come from
expected.py; new sums are shown next to the test.
"""

import copy
import re

import pytest
from openpyxl import load_workbook

import main as main_module
from dashboard_generator import generate_dashboard
from financial_mapper import build_financial_summary
from html_dashboard_generator import generate_html_dashboard
from main import run
from normalizer import normalize_parsed_data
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
    # Last year ended with a net credit of 20,000, this year with a cost of 10,000. That is worse, not better.
    def edit(rows):
        rows["Direkte omkostninger i alt"][YTD].value = 10000
        rows["Direkte omkostninger i alt"][YTD_PREVIOUS].value = -20000

    _, html, workbook = run_edited(edit)

    assert _comparison(html, "Udvikling ÅTD", "Direkte omkostninger") == ["Forværret", "10.000 kr.", "-20.000 kr."]
    assert _excel_row(workbook, "Udvikling ÅTD", "Direkte omkostninger")[1:4] == (10000, -20000, 30000)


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
            generate_dashboard(normalized, mapped, tmp_path / "dashboard.xlsx")
