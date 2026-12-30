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

from lookup import REVENUE_TOTAL_NAMES, find_result, find_total as _find_total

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


def _restore_blocks(parsed_data):
    """Give the rows of the balance sheet their block when the AKTIVER heading is missing.

    The parser reads the block from the headings. Without this one, every asset
    would count as part of the result.
    """
    totals = parsed_data.get("totals", [])
    assets = _find_total(totals, "aktiver i alt")
    result = find_result(totals) or _find_total(totals, "resultat før skat")
    if assets is None or result is None or assets.get("block") == "aktiver":
        return parsed_data

    def restored(row):
        if row["row"] <= result["row"]:
            return row
        return {**row, "block": "aktiver" if row["row"] <= assets["row"] else "passiver"}

    return {**parsed_data, **{key: [restored(row) for row in parsed_data.get(key, [])] for key in ("accounts", "totals")}}


def _asset_test(totals):
    """Return a function that tells whether a row is an asset."""
    assets = _find_total(totals, "aktiver i alt")
    if assets is None:
        # Without the PASSIVER heading too, a negative equity would be shown as a positive one.
        raise UnsupportedFormatError(
            "Fortegnene kan ikke afgøres, fordi rækken 'AKTIVER I ALT' mangler. "
            "Så kan det ikke ses, hvor aktiverne slutter."
        )
    if assets.get("block") != "aktiver":
        raise UnsupportedFormatError(
            "Fortegnene kan ikke afgøres, fordi både overskriften 'AKTIVER' og resultatet mangler. "
            "Så kan det ikke ses, hvor resultatopgørelsen slutter."
        )
    # The PASSIVER heading can be missing too, so the total ends the block.
    return lambda row: row.get("block") == "aktiver" and row["row"] <= assets["row"]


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

    parsed_data = _restore_blocks(parsed_data)
    totals = parsed_data.get("totals", [])
    convention, reason = detect_sign_convention(parsed_data)

    if convention == CONVENTION_NATURAL:
        keeps_sign = lambda row: True
    else:
        keeps_sign = _asset_test(totals)

    normalized = dict(parsed_data)
    normalized["accounts"] = [
        _copy_with_factor(row, 1.0 if keeps_sign(row) else -1.0)
        for row in parsed_data.get("accounts", [])
    ]
    normalized["totals"] = [
        _copy_with_factor(row, 1.0 if keeps_sign(row) else -1.0)
        for row in parsed_data.get("totals", [])
    ]
    normalized["sign_convention"] = {
        "convention": convention,
        "reason": reason,
    }

    return normalized
