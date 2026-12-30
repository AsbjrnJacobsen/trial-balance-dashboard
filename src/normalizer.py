"""Sign normalisation of parsed trial balances.

Bookkeeping exports usually follow a credit-negative convention: revenue,
equity and debt are negative, costs and assets are positive. Read as they are,
a loss is shown as a profit and the other way round.

This module detects the convention and turns all amounts into an intuitive
one that the rest of the pipeline can rely on:

- Income statement: positive = adds to the profit
  (revenue positive, costs negative, result > 0 = profit)
- Assets: positive = asset (unchanged for a credit-negative export)
- Liabilities: positive = normal debt/equity

The convention is detected per file from the signs of the revenue and the
liabilities - never from assumptions about a certain bookkeeping program. If the
signs are missing or point in different directions, the file is rejected.
"""

from lookup import REVENUE_TOTAL_NAMES, find_total as _find_total

VALUE_KEYS = ("current_period", "previous_period", "current_ytd", "previous_ytd")

CONVENTION_CREDIT_NEGATIVE = "credit_negative"
CONVENTION_NATURAL = "natural"


class UnsupportedFormatError(Exception):
    """The file can be parsed, but its content cannot be interpreted safely."""


def detect_sign_convention(parsed_data):
    """Work out the sign convention from the file's own figures.

    Returns (convention, reason). Credit-negative is recognised by a negative
    revenue total and/or negative liabilities. Raises UnsupportedFormatError if
    neither can tell, or if they disagree: a guess can turn a loss into a profit.
    """
    totals = parsed_data.get("totals", [])
    found = []

    revenue = _find_total(totals, *REVENUE_TOTAL_NAMES)
    if revenue is not None:
        value = revenue.get("current_ytd")
        if value:
            convention = CONVENTION_CREDIT_NEGATIVE if value < 0 else CONVENTION_NATURAL
            found.append((convention, f"'{revenue['name']}' er {'negativ' if value < 0 else 'positiv'} ({value:,.2f})"))

    liabilities = _find_total(totals, "passiver i alt")
    assets = _find_total(totals, "aktiver i alt")
    if liabilities is not None and assets is not None:
        liab_value = liabilities.get("current_ytd")
        asset_value = assets.get("current_ytd")
        if liab_value and asset_value and asset_value > 0:
            if liab_value < 0:
                found.append((CONVENTION_CREDIT_NEGATIVE, "aktiver er positive og passiver negative"))
            else:
                found.append((CONVENTION_NATURAL, "både aktiver og passiver er positive"))

    if not found:
        raise UnsupportedFormatError(
            "Fortegnene kan ikke afgøres, fordi der mangler beløb år til dato for både omsætning og "
            "passiver (eller aktiver). Et gæt kunne vise et underskud som et overskud."
        )
    if len({convention for convention, _ in found}) > 1:
        raise UnsupportedFormatError(
            f"Fortegnene peger i hver sin retning: {found[0][1]}, men {found[1][1]}. "
            "Et gæt kunne vise et underskud som et overskud."
        )
    return found[0]


def _row_factor(row, convention, anchors):
    if convention != CONVENTION_CREDIT_NEGATIVE:
        return 1.0

    block = row.get("block")

    if block == "resultat":
        return -1.0
    if block == "aktiver":
        return 1.0
    if block == "passiver":
        return -1.0

    # Fallback for exports without block headings: use the position of the
    # total rows as anchors.
    row_no = row.get("row", 0)

    if anchors["result_row"] is not None and row_no <= anchors["result_row"]:
        return -1.0
    if anchors["assets_row"] is not None and row_no <= anchors["assets_row"]:
        return 1.0
    return -1.0


def _copy_with_factor(row, factor):
    normalized = dict(row)

    for key in VALUE_KEYS:
        value = row.get(key)
        normalized[key] = value * factor if value is not None else None

    return normalized


def normalize_parsed_data(parsed_data):
    """Return a copy of parsed_data with normalised signs.

    Raises UnsupportedFormatError if the file has no total rows - then neither
    the convention nor the key figures can be found safely, and a dashboard
    would be misleading.
    """
    totals = parsed_data.get("totals", [])

    if all(row.get(key) is None for row in totals for key in VALUE_KEYS):
        raise UnsupportedFormatError(
            "Saldobalancen indeholder ingen totalrækker (fx 'Omsætning i alt', "
            "'RESULTAT EFTER SKAT'). Eksportér en GRUPPERET saldobalance med "
            "sektioner og totaler - en flad kontoliste kan ikke tolkes sikkert."
        )

    convention, reason = detect_sign_convention(parsed_data)

    result_total = _find_total(totals, "resultat efter skat", "periodens resultat efter skat", "resultat før skat")
    assets_total = _find_total(totals, "aktiver i alt")

    anchors = {
        "result_row": result_total["row"] if result_total else None,
        "assets_row": assets_total["row"] if assets_total else None,
    }

    normalized = dict(parsed_data)
    normalized["accounts"] = [
        _copy_with_factor(row, _row_factor(row, convention, anchors))
        for row in parsed_data.get("accounts", [])
    ]
    normalized["totals"] = [
        _copy_with_factor(row, _row_factor(row, convention, anchors))
        for row in parsed_data.get("totals", [])
    ]
    normalized["sign_convention"] = {
        "convention": convention,
        "reason": reason,
    }

    return normalized
