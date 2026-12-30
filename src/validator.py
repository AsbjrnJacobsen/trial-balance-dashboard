"""Consistency checks of normalised trial balance data.

A trial balance carries its own control totals: the "Nulkontrol" (zero check)
row, the balance equation (assets = debt + equity) and the gross profit can all
be recomputed. If a check fails, the parsing or the source file is unreliable,
and the dashboard must say so clearly instead of guessing.
"""

from lookup import (
    DIRECT_COST_TOTAL_NAMES,
    REVENUE_TOTAL_NAMES,
    find_result,
    find_total as _find_total,
)

TOLERANCE = 1.0  # kr. - rounding noise in exports


def _check(name, ok, detail):
    """ok is True (passed), False (failed) or None (could not be run)."""
    return {"name": name, "ok": ok, "detail": detail}


def _not_run(name, amounts):
    missing = ", ".join(f"'{label}'" for label, value in amounts.items() if value is None)
    return _check(name, None, f"Ikke udført - beløb mangler for {missing}.")


def _fmt(value):
    return f"{value:,.2f} kr."


def validate_normalized_data(normalized):
    """Run the four consistency checks. Every check gets an explicit outcome."""
    totals = normalized.get("totals", [])
    accounts = normalized.get("accounts", [])

    def total(*names):
        row = _find_total(totals, *names)
        return row.get("current_ytd") if row else None

    has_liabilities_row = _find_total(totals, "passiver i alt") is not None

    return [
        _check_zero(total("nulkontrol")),
        _check_balance(
            total("aktiver i alt"), total("gæld i alt"), total("egenkapital i alt"), total("passiver i alt"),
            has_liabilities_row,
        ),
        _check_gross_profit(
            total(*REVENUE_TOTAL_NAMES), total(*DIRECT_COST_TOTAL_NAMES), total("dækningsbidrag")
        ),
        _check_result((find_result(totals) or {}).get("current_ytd"), accounts),
    ]


def _check_zero(value):
    """1. Nulkontrol (zero check): the export's own checksum must be 0."""
    if value is None:
        return _not_run("Nulkontrol", {"Nulkontrol": value})

    ok = abs(value) <= TOLERANCE
    return _check(
        "Nulkontrol", ok,
        "Eksportens nulkontrol er 0." if round(value, 2) == 0 else
        f"Eksportens nulkontrol afviger {_fmt(abs(value))} fra 0. Op til {_fmt(TOLERANCE)} godtages som afrunding." if ok else
        f"Nulkontrol er {_fmt(value)} - burde være 0.",
    )


def _check_balance(assets, debt, equity, liabilities, has_liabilities_row):
    """2. Assets = debt + equity, and = the liabilities total if the file has one."""
    amounts = {"Aktiver i alt": assets, "Gæld i alt": debt, "Egenkapital i alt": equity}
    if has_liabilities_row:
        amounts["Passiver i alt"] = liabilities
    # A missing amount must not hide a difference between the others.
    expected = None if None in (debt, equity) else debt + equity
    if None not in (assets, expected) and abs(assets - expected) > TOLERANCE:
        return _check(
            "Balance", False,
            f"Aktiver ({_fmt(assets)}) matcher ikke gæld + egenkapital ({_fmt(expected)}).",
        )
    if None not in (assets, liabilities) and abs(liabilities - assets) > TOLERANCE:
        return _check(
            "Balance", False,
            f"Passiver ({_fmt(liabilities)}) matcher ikke aktiver ({_fmt(assets)}).",
        )
    if None not in (liabilities, expected) and abs(liabilities - expected) > TOLERANCE:
        return _check(
            "Balance", False,
            f"Passiver ({_fmt(liabilities)}) matcher ikke gæld + egenkapital ({_fmt(expected)}).",
        )
    if None in amounts.values():
        return _not_run("Balance", amounts)
    return _check("Balance", True, "Aktiver = gæld + egenkapital.")


def _check_gross_profit(revenue, direct, gross):
    """3. Gross profit = revenue - direct costs."""
    if None in (revenue, direct, gross):
        return _not_run(
            "Dækningsbidrag",
            {"Omsætning i alt": revenue, "Direkte omkostninger i alt": direct, "Dækningsbidrag": gross},
        )

    # Costs are negative after normalisation, so gross profit = revenue + direct.
    expected = revenue + direct
    ok = abs(gross - expected) <= TOLERANCE
    return _check(
        "Dækningsbidrag", ok,
        "Dækningsbidraget stemmer med omsætning minus direkte omkostninger." if ok else (
            f"Dækningsbidrag ({_fmt(gross)}) matcher ikke efterregning ({_fmt(expected)})."
        ),
    )


def _check_result(result, accounts):
    """4. The result must equal the sum of all account rows in the income statement."""
    rows = [row for row in accounts if row.get("block") == "resultat"]
    missing = [f"konto {row.get('account_no')}" for row in rows if row.get("current_ytd") is None]
    if not rows:
        missing.append("resultatkonti")
    if result is None:
        missing.append("Resultat efter skat")
    if missing:
        return _not_run("Resultat-efterregning", dict.fromkeys(missing))

    recomputed = sum(row["current_ytd"] for row in rows)

    ok = abs(result - recomputed) <= TOLERANCE
    return _check(
        "Resultat-efterregning", ok,
        "Resultatet stemmer med summen af alle resultatkonti." if ok else (
            f"Resultat ({_fmt(result)}) matcher ikke summen af resultatkonti ({_fmt(recomputed)})."
        ),
    )


def validation_passed(checks):
    """True only if every check was run and passed."""
    return all(check["ok"] is True for check in checks)
