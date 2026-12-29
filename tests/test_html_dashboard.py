"""End to end: the HTML dashboard must tell the right story."""


def _generate(report_grouped, tmp_path):
    from html_dashboard_generator import generate_html_dashboard

    output = generate_html_dashboard(report_grouped, tmp_path / "dashboard.html")
    return output.read_text(encoding="utf-8")


def test_dashboard_shows_loss_not_profit(report_grouped, tmp_path):
    html = _generate(report_grouped, tmp_path)

    assert "Virksomheden har underskud" in html
    assert "Virksomheden tjener penge" not in html
    assert "-61.235 kr." in html  # -61,234.90 in whole kroner


def test_dashboard_shows_period(report_grouped, tmp_path):
    html = _generate(report_grouped, tmp_path)

    assert "01.04.26 - 30.06.26" in html
    assert "01.01.26 - 30.06.26" in html


def test_dashboard_shows_validation_banner(report_grouped, tmp_path):
    html = _generate(report_grouped, tmp_path)

    assert "Tallene er kontrolleret" in html
    assert "alle tjek bestået" in html


def test_dashboard_equity_story_is_correct(report_grouped, tmp_path):
    html = _generate(report_grouped, tmp_path)

    assert "Egenkapitalen er positiv" in html
    assert "Egenkapitalen er negativ" not in html


def test_dashboard_amounts_are_whole_kroner(report_grouped, tmp_path):
    html = _generate(report_grouped, tmp_path)

    # Revenue is 900,000.75: no decimals in the display, and rounded up.
    assert ",75 kr." not in html
    assert "900.001 kr." in html


def test_main_pipeline_exit_codes(grouped_file, flat_file, tmp_path):
    import main as main_module

    assert main_module.run([str(grouped_file), "--output-dir", str(tmp_path / "ok")]) == 0
    assert main_module.run([str(flat_file), "--output-dir", str(tmp_path / "flat")]) == 1


def test_bars_and_axis_share_one_scale():
    from html_dashboard_generator import _single_bar_chart

    # The axis is rounded up to 500k, so a bar of 350,000 must fill 70 % of it.
    html = _single_bar_chart("Balance", [{"name": "Aktiver", "value": 350000}])

    assert ">500k</span>" in html
    assert "width: 70.0%" in html
