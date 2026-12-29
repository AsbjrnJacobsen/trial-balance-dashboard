"""End-to-end tests of the command line: broken files must give a readable error
message and exit code 1 - never a raw traceback."""

import zipfile

from openpyxl import Workbook, load_workbook

from main import run
from sample_trial_balance import write_grouped


def test_valid_file_runs_the_whole_pipeline(grouped_file, tmp_path):
    exit_code = run([str(grouped_file), "--output-dir", str(tmp_path)])

    assert exit_code == 0
    assert (tmp_path / "dashboards" / "regnskab_dashboard.html").exists()
    assert (tmp_path / "dashboards" / "regnskab_dashboard.xlsx").exists()
    assert not (tmp_path / "parsed_data.json").exists()  # opt-in, see test_incomplete_files.py


def test_corrupt_file_gives_readable_error(tmp_path, capsys):
    corrupt = tmp_path / "corrupt.xlsx"
    corrupt.write_bytes(b"this is not a spreadsheet")

    exit_code = run([str(corrupt), "--output-dir", str(tmp_path / "out")])

    err = capsys.readouterr().err
    assert exit_code == 1
    assert "FEJL" in err
    assert "corrupt.xlsx" in err
    assert "Traceback" not in err


def test_zip_without_spreadsheet_gives_readable_error(tmp_path, capsys):
    fake = tmp_path / "disguised.xlsx"
    with zipfile.ZipFile(fake, "w") as archive:
        archive.writestr("content.txt", "just a text file in a zip")

    exit_code = run([str(fake), "--output-dir", str(tmp_path / "out")])

    err = capsys.readouterr().err
    assert exit_code == 1
    assert "FEJL" in err
    assert "Traceback" not in err


def test_empty_spreadsheet_is_rejected_as_unsupported(tmp_path, capsys):
    empty = tmp_path / "empty.xlsx"
    Workbook().save(empty)

    exit_code = run([str(empty), "--output-dir", str(tmp_path / "out")])

    err = capsys.readouterr().err
    assert exit_code == 1
    assert "totalrækker" in err
    assert "Traceback" not in err


def test_missing_file_gives_readable_error(tmp_path, capsys):
    exit_code = run([str(tmp_path / "does-not-exist"), "--output-dir", str(tmp_path / "out")])

    err = capsys.readouterr().err
    assert exit_code == 1
    assert "FEJL" in err


def test_failed_check_gives_warning_banner_and_exit_code_2(tmp_path):
    # Raise the asset total by 1,000 kr., so the balance no longer adds up.
    source = write_grouped(tmp_path / "unbalanced.xlsx")
    workbook = load_workbook(source)
    for row in workbook.active.iter_rows():
        if row[1].value == "AKTIVER I ALT":
            row[4].value += 1000
    workbook.save(source)

    exit_code = run([str(source), "--output-dir", str(tmp_path / "out")])

    html = (tmp_path / "out" / "dashboards" / "regnskab_dashboard.html").read_text(encoding="utf-8")
    assert exit_code == 2
    assert "kontroltjek fejlede" in html
    assert "alle tjek bestået" not in html
