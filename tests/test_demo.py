"""The demo must produce a dashboard with the figures from expected.py."""

import demo


def test_demo_writes_dashboard_with_the_right_figures(tmp_path):
    assert demo.main(["--output-dir", str(tmp_path)]) == 0

    html = (tmp_path / "dashboards" / "regnskab_dashboard.html").read_text(encoding="utf-8")

    # expected.py, rounded to whole kroner and written the Danish way.
    for amount in (
        "900.001",     # revenue            900,000.75
        "360.000",     # gross profit       360,000.30
        "-61.235",     # result             -61,234.90
        "1.053.088",   # break-even       1,053,088.00
        "-153.087",    # safety margin     -153,087.25
        "241.235",     # debt               241,234.90
        "108.765",     # equity             108,765.10
        "350.000",     # assets             350,000.00
    ):
        assert f">{amount} kr.<" in html, amount

    assert ">40,0%<" in html
