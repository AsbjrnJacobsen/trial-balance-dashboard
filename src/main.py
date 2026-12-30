"""Command line entry point: trial balance (.xlsx) in, dashboards out.

Pipeline: parse -> normalise signs -> validate -> key figures -> report model
-> HTML dashboard (main output) + Excel control output.
"""

import argparse
import sys
from pathlib import Path

from excel_parser import (
    UnreadableFileError,
    parse_excel_file,
    parse_first_input_file,
    save_parsed_data,
)
from normalizer import normalize_parsed_data, UnsupportedFormatError
from validator import validate_normalized_data, validation_passed
from financial_mapper import build_financial_summary
from report_model import build_report_model
from dashboard_generator import generate_dashboard
from html_dashboard_generator import generate_html_dashboard


def _configure_console():
    # Windows consoles often use cp1252; avoid UnicodeEncodeError on æøå.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def _parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="regnskab",
        description="Generér et visuelt dashboard ud fra en grupperet saldobalance-eksport (.xlsx).",
    )
    parser.add_argument(
        "input",
        nargs="?",
        default="data/input",
        help="Sti til .xlsx-fil eller mappe med .xlsx-filer (standard: data/input)",
    )
    parser.add_argument(
        "--output-dir",
        default="output",
        help="Mappe til output (standard: output)",
    )
    parser.add_argument(
        "--save-parsed",
        action="store_true",
        help="Gem også de indlæste rækker i parsed_data.json til fejlsøgning (indeholder regnskabets konti og beløb)",
    )
    return parser.parse_args(argv)


def run(argv=None):
    _configure_console()
    args = _parse_args(argv)

    try:
        return _run_pipeline(args)
    except (FileNotFoundError, UnreadableFileError) as error:
        print(f"FEJL: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        # Last resort: an unexpected file must give an error message, not a traceback.
        print(f"UVENTET FEJL: {type(error).__name__}: {error}", file=sys.stderr)
        print(
            "Filen kunne ikke behandles. Kontrollér at den er en almindelig "
            "grupperet saldobalance-eksport (.xlsx). Vil du rapportere fejlen, "
            "så send fejlteksten og et eksempel med opdigtede tal - aldrig det "
            "rigtige regnskab.",
            file=sys.stderr,
        )
        return 1


def _run_pipeline(args):
    input_path = Path(args.input)
    output_dir = Path(args.output_dir)

    print("Regnskab starter...")

    if input_path.is_file():
        parsed_data = parse_excel_file(input_path)
    else:
        parsed_data = parse_first_input_file(input_path)

    for row in parsed_data["skipped_rows"]:
        name = f"'{row['name']}'" if row["name"] else "(uden navn)"
        print(
            f"OBS: Række {row['row']} {name} har beløb, men intet kontonummer. "
            "Den er ikke talt med. Er det en konto, så skriv nummeret, og prøv igen.",
            file=sys.stderr,
        )

    excel_path = output_dir / "dashboards" / "regnskab_dashboard.xlsx"
    if excel_path.resolve() == Path(parsed_data["source_file"]).resolve():
        print(
            f"FEJL: Excel-outputtet ville overskrive inputfilen '{excel_path}'. "
            "Vælg en anden --output-dir, eller flyt filen.",
            file=sys.stderr,
        )
        return 1

    if args.save_parsed:
        # Opt-in: the dump holds the accounts and amounts of the source file.
        parsed_output = save_parsed_data(parsed_data, output_dir / "parsed_data.json")
        print(f"Parsed data: {parsed_output}")

    try:
        normalized = normalize_parsed_data(parsed_data)
    except UnsupportedFormatError as error:
        print(f"FEJL: {error}", file=sys.stderr)
        return 1

    checks = validate_normalized_data(normalized)

    for check in checks:
        marker = {True: "OK ", False: "OBS", None: "-- "}[check["ok"]]
        print(f"  [{marker}] {check['name']}: {check['detail']}")

    mapped_data = build_financial_summary(normalized)
    report = build_report_model(normalized, mapped_data, checks)

    dashboard_output = generate_dashboard(normalized, mapped_data, report, excel_path)
    html_output = generate_html_dashboard(
        report, output_dir / "dashboards" / "regnskab_dashboard.html"
    )

    convention = (normalized.get("sign_convention") or {}).get("convention", "ukendt")

    print("")
    print("Færdig.")
    print(f"Kilde: {parsed_data['source_file']}")
    print(f"Periode: {parsed_data.get('period') or 'ikke fundet'}")
    print(f"Fortegnskonvention: {convention}")
    print(f"Kontolinjer fundet: {len(parsed_data['accounts'])}")
    print(f"Totalrækker fundet: {len(parsed_data['totals'])}")
    print(f"Excel-kontroloutput: {dashboard_output}")
    print(f"HTML-dashboard: {html_output}")

    if not validation_passed(checks):
        print("")
        print(
            "ADVARSEL: Ikke alle kontroltjek blev bestået - se linjerne med OBS (fejlet) "
            "og -- (ikke udført) ovenfor.",
            file=sys.stderr,
        )
        return 2

    return 0


def main():
    sys.exit(run())


if __name__ == "__main__":
    main()
