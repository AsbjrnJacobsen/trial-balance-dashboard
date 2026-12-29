"""The Excel control output must show the same signs as the HTML dashboard."""

import pytest
from openpyxl import load_workbook

from main import run
from sample_trial_balance import write_grouped
from tests import expected


def _sheet_rows(path, sheet_name):
    sheet = load_workbook(path)[sheet_name]
    return {row[0]: row[1:] for row in sheet.iter_rows(min_row=5, values_only=True) if row[0]}


@pytest.fixture(scope="module")
def excel_output(grouped_file, tmp_path_factory):
    output_dir = tmp_path_factory.mktemp("excel")
    assert run([str(grouped_file), "--output-dir", str(output_dir)]) == 0
    return output_dir / "dashboards" / "regnskab_dashboard.xlsx"


def test_ytd_sheet_keeps_the_sign_of_a_loss(excel_output):
    current, previous, change, change_percent, status = _sheet_rows(excel_output, "Udvikling ÅTD")["Resultat efter skat"][:5]

    assert current == pytest.approx(expected.RESULT)
    assert previous == pytest.approx(expected.PREVIOUS_RESULT)
    assert change == pytest.approx(-168234.90)  # -61,234.90 - 107,000.00
    assert change_percent == pytest.approx(-1.5723, abs=0.0001)  # -168,234.90 / 107,000
    assert status == "Forværret"


def test_period_sheet_keeps_the_sign_of_a_loss(excel_output):
    current, previous = _sheet_rows(excel_output, "Udvikling periode")["Resultat efter skat"][:2]

    assert current == pytest.approx(expected.PERIOD_RESULT)
    assert previous == pytest.approx(expected.PREVIOUS_PERIOD_RESULT)


def test_direct_costs_may_be_called_vareforbrug(tmp_path):
    source = write_grouped(tmp_path / "vareforbrug.xlsx")
    workbook = load_workbook(source)
    for row in workbook.active.iter_rows(min_col=2, max_col=2):
        if row[0].value in ("Direkte omkostninger", "Direkte omkostninger i alt"):
            row[0].value = row[0].value.replace("Direkte omkostninger", "Vareforbrug")
    workbook.save(source)

    assert run([str(source), "--output-dir", str(tmp_path / "out")]) == 0

    output = tmp_path / "out" / "dashboards" / "regnskab_dashboard.xlsx"
    share = _sheet_rows(output, "Kundeoverblik")["Direkte omkostninger"][0]
    assert share == pytest.approx(0.60)  # 540,000.45 / 900,000.75
