"""Parser for trial balance ("saldobalance") exports (.xlsx).

Reads an exported trial balance and returns a raw, structured model: account
rows, total rows, sections and period metadata. The parser does NOT change any
signs - normalizer.py does that afterwards.

Supported layout (a typical Danish bookkeeping export):
- Title row: "Saldobalance for perioden dd.mm.yy - dd.mm.yy"
- Group row: "Perioden" / "År til dato" (period / year to date)
- Header row: "Nr." | "Navn" | amount columns | optional "Note"
- Account rows with the account number in column A
- Section headings and "... i alt" (total) rows in column B
"""

from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
import json
import math
import re
import zipfile


class UnreadableFileError(Exception):
    """The file cannot be read safely: not a valid spreadsheet, no known header row, or an invalid amount."""


# Top-level blocks in the report. They decide whether a row belongs to the
# income statement or the balance sheet, but are too coarse to be a "section".
BLOCK_NAMES = {
    "resultatopgørelse": "resultat",
    "aktiver": "aktiver",
    "passiver": "passiver",
    "hensættelser": "passiver",
}

# Column roles known by the rest of the pipeline.
COLUMN_ROLES = ("current_period", "previous_period", "current_ytd", "previous_ytd")

# Everything a column heading may say. One with other words, such as "budget", holds other figures.
_KNOWN_IN_HEADING = re.compile(
    r"indeværende|året før|sidste|forrige|år til dato|perioden?|samme|i år|år|beløb|saldo|dkk|kr|[\W\d_]+"
)


def _clean_text(value):
    if value is None:
        return None

    text = str(value).replace("\xa0", " ").strip()
    return text if text else None


def _as_number(value):
    if isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        return float(value)

    if isinstance(value, str):
        cleaned = value.strip()
        if re.fullmatch(r"-? ?(\d+|\d{1,3}(\.\d{3})+|\d{1,3}([ \xa0\u202f]\d{3})+)(,\d+)?", cleaned):
            return float(re.sub(r"[.\s]", "", cleaned).replace(",", "."))

        # Looks like a number but is not a Danish one: "1234.50" would become 123,450.
        # NaN makes parse_excel_file refuse the file.
        if re.fullmatch(r"[-+.,\d\s]*\d[-+.,\d\s]*|[-+]?(nan|inf|infinity)", cleaned, re.IGNORECASE):
            return math.nan

    return None


def _account_number(value):
    text = _clean_text(value)

    if not text:
        return None

    # Do not read negative totals or decimals as account numbers.
    if text.startswith("-"):
        return None

    if re.fullmatch(r"\d{3,10}", text):
        return text

    return None


def _normalize(text):
    if not text:
        return ""

    return str(text).lower().replace("\xa0", " ").strip()


def _is_total_row(name):
    lower_name = _normalize(name)

    return (
        re.search(r"\bi alt\b", lower_name) is not None  # not "Investering i alternativer"
        or lower_name in {
            "dækningsbidrag",
            "resultat før afskrivninger",
            "resultat før renter",
            "resultat før ekstraordinære poster",
            "resultat før skat",
            "resultat efter skat",
            "periodens resultat efter skat",
            "nulkontrol",
        }
    )


def _get_row_label(values):
    # Account rows and section rows usually have the name in column B.
    if len(values) > 1:
        second = _clean_text(values[1])
        if second:
            return second

    for value in values:
        text = _clean_text(value)
        if text and _as_number(text) is None:
            return text

    return None


def _extract_period(values):
    for value in values:
        text = _clean_text(value)
        if not text:
            continue

        match = re.search(r"perioden\s+(.+)$", text, re.IGNORECASE)
        if match:
            return match.group(1).strip()

    return None


def _is_header_row(values):
    first = _normalize(values[0]) if len(values) > 0 else ""
    second = _normalize(values[1]) if len(values) > 1 else ""
    return first in {"nr.", "nr", "konto", "kontonr."} and second in {"navn", "tekst", "kontonavn"}


def _is_group_row(values):
    texts = [_normalize(value) for value in values[2:] if _clean_text(value)]
    return bool(texts) and all(text in {"perioden", "år til dato"} for text in texts)


def _map_columns(group_row, header_row):
    """Find the column indexes for current/previous period and year to date.

    group_row is the row with "Perioden" / "År til dato" (may be None).
    header_row is the row with "Indeværende år..." / "Året før..." per column.
    """
    columns = {}
    current_group = None

    for index in range(2, len(header_row)):
        group_text = _clean_text(group_row[index]) if group_row and index < len(group_row) else None
        if group_text:
            current_group = _normalize(group_text)

        label = _clean_text(header_row[index])
        if not label:
            continue

        normalized = _normalize(label)

        if _KNOWN_IN_HEADING.sub("", f"{current_group or ''} {normalized}"):
            continue

        if "indeværende" in normalized or normalized.startswith("i år"):
            side = "current"
        elif "året før" in normalized or "sidste år" in normalized or "forrige" in normalized:
            side = "previous"
        else:
            continue

        # Only columns that say so are year to date. A second pair could be another quarter.
        scope = "ytd" if "år til dato" in f"{current_group} {normalized}" else "period"

        role = f"{side}_{scope}"
        if role in columns:
            first, second = (get_column_letter(number + 1) for number in (columns[role]["index"], index))
            raise UnreadableFileError(
                f"Overskrifterne i kolonne {first} og {second} betyder det samme, og kolonnerne gættes ikke. "
                "Der skal stå 'Perioden' over det ene sæt kolonner og 'År til dato' over det andet."
            )
        columns[role] = {"index": index, "label": label}

    return columns


def _row_amounts(values, columns, row_index):
    """Return the amount per column role for one row. Refuse a cell that holds something else."""
    amounts = {}

    for role in COLUMN_ROLES:
        meta = columns.get(role)
        cell = values[meta["index"]] if meta and meta["index"] < len(values) else None
        value = _as_number(cell)
        if value is None and _clean_text(cell) not in {None, "-", "\u2013"} and any(map(_clean_text, values[:2])):
            # Without a number or a name it is not an amount, but a heading or a page number.
            value = math.nan
        if value is not None and not math.isfinite(value):
            # NaN compares as False with everything, so it would slip past the checks.
            raise UnreadableFileError(
                f"Ugyldigt beløb '{cell}' i række {row_index}, "
                f"kolonne {get_column_letter(meta['index'] + 1)}. Ret cellen, og prøv igen."
            )
        amounts[role] = value

    return amounts


def _is_section_heading(values, has_amounts):
    if has_amounts:
        return False

    first = _clean_text(values[0]) if len(values) > 0 else None
    second = _clean_text(values[1]) if len(values) > 1 else None

    # Most exports have headings in column B and blank/nbsp in column A.
    if second and not _account_number(first):
        return True

    texts = [_clean_text(value) for value in values if _clean_text(value)]
    non_numeric_texts = [text for text in texts if _as_number(text) is None]

    return len(non_numeric_texts) == 1


def parse_excel_file(file_path):
    try:
        workbook = load_workbook(file_path, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, KeyError) as error:
        raise UnreadableFileError(
            f"'{file_path}' kunne ikke læses som en gyldig .xlsx-fil. "
            f"Eksportér saldobalancen som almindelig Excel (.xlsx) - gamle "
            f".xls-filer, krypterede filer og andre formater understøttes ikke. "
            f"(Teknisk årsag: {type(error).__name__}: {error})"
        ) from error

    worksheet = workbook.active

    accounts = []
    totals = []
    raw_rows = []

    current_section = None
    current_block = None
    period = None
    columns = {}
    header = None
    previous_values = None
    skipped_rows = []

    for row_index, row in enumerate(worksheet.iter_rows(values_only=True), start=1):
        values = list(row)

        if period is None:
            period = _extract_period(values)

        if not columns and _is_header_row(values):
            columns = _map_columns(previous_values, values)
            header = [_normalize(value) for value in values]
            previous_values = values
            continue

        previous_values = values

        # Both heading rows can be repeated at the top of a new page.
        if _is_header_row(values):
            if columns and [_normalize(value) for value in values] != header:
                raise UnreadableFileError(f"Række {row_index} har andre overskrifter end den første overskriftsrække.")
            continue
        if columns and _is_group_row(values):
            continue

        amounts = _row_amounts(values, columns, row_index)
        amount_values = [amounts[role] for role in COLUMN_ROLES if amounts.get(role) is not None]

        row_label = _get_row_label(values)

        if not row_label and not amount_values:
            continue

        raw_rows.append({
            "row": row_index,
            "section": current_section,
            "block": current_block,
            "values": [str(value) if value is not None else None for value in values]
        })

        account_no = _account_number(values[0]) if len(values) > 0 else None
        account_name = _clean_text(values[1]) if len(values) > 1 else None

        if columns and not _is_total_row(row_label):
            # An account must not disappear because its number or name is unusual.
            number = _clean_text(values[0]) or ""
            if number.isdecimal():
                account_no = number
            if amount_values and number and not (account_no and account_name):
                problem = f"kontonummeret '{number}' kan ikke læses" if account_name else "kontonavn mangler"
                raise UnreadableFileError(f"Række {row_index} har beløb, men {problem}. Ret cellen, og prøv igen.")
            if amount_values and not number:
                # An account without its number, or a subtotal with a name we do not know.
                skipped_rows.append({"row": row_index, "name": account_name})

        # 1. Account rows first - account names can contain words such as
        #    "resultat", so total-row detection must not run before this. An
        #    account without amounts is kept, so the validator can see the gap.
        keep_if_blank = columns and _normalize(account_name) not in BLOCK_NAMES
        if account_no and account_name and (amount_values or keep_if_blank):
            accounts.append({
                "row": row_index,
                "section": current_section,
                "block": current_block,
                "account_no": account_no,
                "name": account_name,
                "current_period": amounts["current_period"],
                "previous_period": amounts["previous_period"],
                "current_ytd": amounts["current_ytd"],
                "previous_ytd": amounts["previous_ytd"],
            })
            continue

        # 2. Total rows. One without amounts is kept too, so the validator can see the gap.
        if row_label and (amount_values or columns) and _is_total_row(row_label):
            totals.append({
                "row": row_index,
                "section": current_section,
                "block": current_block,
                "name": row_label,
                "current_period": amounts["current_period"],
                "previous_period": amounts["previous_period"],
                "current_ytd": amounts["current_ytd"],
                "previous_ytd": amounts["previous_ytd"],
            })
            continue

        # 3. Section and block headings.
        if _is_section_heading(values, bool(amount_values)):
            section_name = row_label
            normalized = _normalize(section_name)

            if normalized in BLOCK_NAMES:
                current_block = BLOCK_NAMES[normalized]
                current_section = None
                continue

            if section_name:
                current_section = section_name

    if "current_period" in columns and "current_ytd" not in columns:
        # Period amounts under a year-to-date heading would pass every check.
        raise UnreadableFileError(
            f"'{file_path}' har kun beløb for perioden og ingen kolonne med 'År til dato'. "
            "Eksportér saldobalancen med både periode og år til dato."
        )

    if "current_ytd" not in columns:
        raise UnreadableFileError(
            f"'{file_path}' har ingen genkendt overskriftsrække med beløbskolonner. "
            "Filen skal være en grupperet saldobalance med totalrækker og en række med "
            "'Nr.', 'Navn' og 'Indeværende år' - kolonnerne gættes ikke."
        )

    return {
        "source_file": str(file_path),
        "sheet_name": worksheet.title,
        "period": period,
        "columns": columns,
        "accounts": accounts,
        "totals": totals,
        "skipped_rows": skipped_rows,
        "raw_rows": raw_rows
    }


def parse_first_input_file(input_dir="data/input"):
    input_path = Path(input_dir)
    files = sorted(input_path.glob("*.xlsx"))

    if not files:
        raise FileNotFoundError(f"Ingen .xlsx-filer fundet i {input_path.resolve()}")

    if len(files) > 1:
        print(f"Advarsel: {len(files)} .xlsx-filer i {input_path} - bruger '{files[0].name}'.")

    return parse_excel_file(files[0])


def save_parsed_data(data, output_path="output/parsed_data.json"):
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with output_file.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    return output_file
