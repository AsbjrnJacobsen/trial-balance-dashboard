import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]

for folder in (ROOT_DIR / "src", ROOT_DIR / "tools"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


# The .xlsx files are generated for each test run, so no spreadsheet is ever
# stored in the repository.


@pytest.fixture(scope="session")
def grouped_file(tmp_path_factory):
    """Grouped trial balance with sections and total rows (the supported format)."""
    from sample_trial_balance import write_grouped
    return write_grouped(tmp_path_factory.mktemp("fixtures") / "sample_grouped.xlsx")


@pytest.fixture(scope="session")
def flat_file(tmp_path_factory):
    """Flat account list without total rows (must be rejected loudly and clearly)."""
    from sample_trial_balance import write_flat
    return write_flat(tmp_path_factory.mktemp("fixtures") / "sample_flat.xlsx")


@pytest.fixture(scope="session")
def parsed_grouped(grouped_file):
    from excel_parser import parse_excel_file
    return parse_excel_file(grouped_file)


@pytest.fixture(scope="session")
def parsed_flat(flat_file):
    from excel_parser import parse_excel_file
    return parse_excel_file(flat_file)


@pytest.fixture(scope="session")
def normalized_grouped(parsed_grouped):
    from normalizer import normalize_parsed_data
    return normalize_parsed_data(parsed_grouped)


@pytest.fixture(scope="session")
def mapped_grouped(normalized_grouped):
    from financial_mapper import build_financial_summary
    return build_financial_summary(normalized_grouped)


@pytest.fixture(scope="session")
def report_grouped(normalized_grouped, mapped_grouped):
    from report_model import build_report_model
    from validator import validate_normalized_data
    checks = validate_normalized_data(normalized_grouped)
    return build_report_model(normalized_grouped, mapped_grouped, checks)
