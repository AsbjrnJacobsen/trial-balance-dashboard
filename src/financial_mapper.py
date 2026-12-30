"""Turns normalised trial balance data into key figures.

Expects data from normalizer.normalize_parsed_data, i.e.:
- income statement: positive = adds to the profit
- balance sheet: assets, debt and equity are positive in the normal case

The groups in the income statement are found from the file's own "... i alt"
(total) rows instead of a hard-coded chart of accounts, so the mapper also
works for businesses with other group names.
"""

from lookup import (
    DIRECT_COST_TOTAL_NAMES,
    REVENUE_TOTAL_NAMES,
    find_result,
    find_total as _find_total,
    normalize_name as _normalize,
)

TOLERANCE = 1.0  # kr. - the same rounding noise as in the validator

RESULT_ROW_NAMES = {
    "dækningsbidrag",
    "resultat før afskrivninger",
    "resultat før renter",
    "resultat før ekstraordinære poster",
    "resultat før skat",
    "resultat efter skat",
    "periodens resultat efter skat",
    "nulkontrol",
}


# A value that is missing in the file stays None all the way to the page. It is
# never turned into 0, because 0 kr. is a real amount.


def _value(item, key="current_ytd"):
    if item is None:
        return None
    return item.get(key)


def _cost(value):
    """A cost is a negative contribution. Shown as a positive amount, so a net credit
    (more returned than bought) stays negative instead of looking like a cost."""
    return None if value is None else 0.0 - value


def _change(current, previous):
    if current is None or previous is None:
        return None, None

    difference = current - previous

    if previous == 0:
        percentage = None
    else:
        percentage = difference / abs(previous)

    return difference, percentage


def _comparison_item(name, current, previous):
    difference, percentage = _change(current, previous)

    return {
        "name": name,
        "current_ytd": current,
        "previous_ytd": previous,
        "change": difference,
        "change_percent": percentage,
    }


def _is_result_block(row, result_row_no):
    if row.get("block") == "resultat":
        return True
    if row.get("block") in ("aktiver", "passiver"):
        return False
    return result_row_no is not None and row.get("row", 0) <= result_row_no


AMOUNT_KEYS = ("current_ytd", "previous_ytd", "current_period", "previous_period")


def _adds_up_groups(item, groups):
    """True if the row is the sum of the last one or more groups in every column.

    One column is not enough: two groups can have the same amount by chance. A
    column where a group has no amount says nothing.
    """
    for count in range(1, len(groups) + 1):
        columns = [
            (item.get(key), [group[key] for group in groups[-count:]]) for key in AMOUNT_KEYS
        ]
        columns = [(total, parts) for total, parts in columns if total is not None and None not in parts]
        if any(total for total, _ in columns) and all(abs(sum(parts) - total) <= TOLERANCE for total, parts in columns):
            return True
    return False


def _collect_groups(totals, accounts, revenue_total, result_total):
    """Find every group in the income statement between revenue and result.

    A row such as "Omkostninger i alt" can add up groups that are already in the
    list. It has no accounts of its own above it and is left out, or its costs
    would be shown twice.

    Returns (cost groups, other income groups) with signed amounts (costs are
    negative) and amounts for display (a cost is positive in a cost group).
    """
    if result_total is None:
        return [], []

    result_row_no = result_total.get("row")
    start_row = revenue_total.get("row", 0) if revenue_total else 0

    expenses = []
    other_income = []
    groups = []
    account_rows = [account.get("row", 0) for account in accounts]
    previous_total_row = start_row

    for item in totals:
        name = _normalize(item["name"])
        rows_above = range(previous_total_row, item.get("row", 0))
        previous_total_row = item.get("row", 0)

        if name in RESULT_ROW_NAMES:
            continue

        if "i alt" not in name:
            continue

        if not _is_result_block(item, result_row_no):
            continue

        row_no = item.get("row", 0)
        if row_no <= start_row or row_no >= (result_row_no or 0):
            continue

        current = item.get("current_ytd")
        previous = item.get("previous_ytd")
        if all(item.get(key) is None for key in AMOUNT_KEYS):
            continue

        display_name = str(item["name"]).strip()
        if display_name.lower().endswith(" i alt"):
            display_name = display_name[: -len(" i alt")].strip()

        # Negative contribution = cost, positive = income (e.g. interest income).
        is_cost = (current or 0) < 0 or (not current and (previous or 0) <= 0)

        # A total of the costs can skip an income group in between.
        same_kind = [row for row, cost in groups if cost == is_cost]
        if not any(row in rows_above for row in account_rows) and (
            _adds_up_groups(item, [row for row, _ in groups]) or _adds_up_groups(item, same_kind)
        ):
            continue
        groups.append((item, is_cost))

        group = {"name": display_name, "signed_current": current, "signed_previous": previous}
        for key in AMOUNT_KEYS:
            group[key] = _cost(item.get(key)) if is_cost else item.get(key)

        if is_cost:
            expenses.append(group)
        else:
            other_income.append(group)

    expenses.sort(key=lambda g: g["current_ytd"] or 0, reverse=True)
    other_income.sort(key=lambda g: g["current_ytd"] or 0, reverse=True)

    return expenses, other_income


def _build_revenue_groups(accounts, revenue_total):
    groups = []

    revenue_row = revenue_total.get("row") if revenue_total else None

    for account in accounts:
        if account.get("block") not in (None, "resultat"):
            continue

        if revenue_row is None or account.get("row", 0) >= revenue_row:
            continue

        current = account.get("current_ytd")
        previous = account.get("previous_ytd")

        groups.append({
            "name": account.get("name"),
            "account_no": account.get("account_no"),
            "section": account.get("section"),
            "current_ytd": current,
            "previous_ytd": previous,
        })

    groups.sort(key=lambda item: item["current_ytd"] or 0, reverse=True)
    return groups


def _gross_profit(gross_total, revenue_total, direct_total, key):
    """The file's own gross profit, else revenue plus the (negative) direct costs."""
    gross = _value(gross_total, key)
    if gross is not None:
        return gross

    revenue = _value(revenue_total, key)
    direct = _value(direct_total, key)
    return None if revenue is None or direct is None else revenue + direct


def build_financial_summary(normalized_data):
    accounts = normalized_data["accounts"]
    totals = normalized_data["totals"]

    revenue_total = _find_total(totals, *REVENUE_TOTAL_NAMES)
    direct_total = _find_total(totals, *DIRECT_COST_TOTAL_NAMES)
    gross_total = _find_total(totals, "dækningsbidrag")
    result_total = find_result(totals)
    assets_total = _find_total(totals, "aktiver i alt")
    equity_total = _find_total(totals, "egenkapital i alt")
    debt_total = _find_total(totals, "gæld i alt")
    liabilities_total = _find_total(totals, "passiver i alt")

    revenue_current = _value(revenue_total)
    revenue_previous = _value(revenue_total, "previous_ytd")

    direct_current = _value(direct_total)
    direct_previous = _value(direct_total, "previous_ytd")

    gross_current = _gross_profit(gross_total, revenue_total, direct_total, "current_ytd")
    gross_previous = _gross_profit(gross_total, revenue_total, direct_total, "previous_ytd")

    # No fallback: a result before tax is not a result after tax, and the cost
    # subtotals overlap with the gross profit, so they cannot be added up.
    result_current = _value(result_total)
    result_previous = _value(result_total, "previous_ytd")

    # The result before tax can still mark where the cost groups end.
    last_result_row = result_total or _find_total(totals, "resultat før skat")
    expense_groups, other_income_groups = _collect_groups(totals, accounts, revenue_total, last_result_row)

    assets_current = _value(assets_total)
    equity_current = _value(equity_total)
    debt_current = _value(debt_total)
    liabilities_current = _value(liabilities_total)

    # Break-even: fixed costs (everything after gross profit, net) divided
    # by the contribution margin. An estimate - it assumes that all costs
    # after gross profit are fixed.
    contribution_margin = None
    if gross_current is not None and revenue_current is not None and revenue_current > 0:
        contribution_margin = gross_current / revenue_current

    fixed_costs, _ = _change(gross_current, result_current)

    if fixed_costs is None or contribution_margin is None or contribution_margin <= 0:
        break_even_revenue = None
        safety_margin = None
    elif fixed_costs <= 0:
        break_even_revenue = 0.0
        safety_margin = revenue_current
    else:
        break_even_revenue = fixed_costs / contribution_margin
        safety_margin = revenue_current - break_even_revenue

    summary = {
        "Omsætning": revenue_current,
        "Dækningsbidrag": gross_current,
        "Resultat efter skat": result_current,
        "Aktiver": assets_current,
        "Egenkapital": equity_current,
        "Gæld": debt_current,
        "Passiver": liabilities_current,
        "Nulpunktsomsætning": break_even_revenue,
        "Sikkerhedsmargin": safety_margin,
        "Dækningsgrad": contribution_margin,
    }

    comparison = [
        _comparison_item("Omsætning", revenue_current, revenue_previous),
        _comparison_item("Direkte omkostninger", _cost(direct_current), _cost(direct_previous)),
        _comparison_item("Dækningsbidrag", gross_current, gross_previous),
        _comparison_item("Resultat efter skat", result_current, result_previous),
        _comparison_item("Gæld", debt_current, _value(debt_total, "previous_ytd")),
        _comparison_item("Egenkapital", equity_current, _value(equity_total, "previous_ytd")),
    ]

    period_key_figures = {
        "Omsætning": {
            "current": _value(revenue_total, "current_period"),
            "previous": _value(revenue_total, "previous_period"),
        },
        "Direkte omkostninger": {
            "current": _cost(_value(direct_total, "current_period")),
            "previous": _cost(_value(direct_total, "previous_period")),
        },
        "Dækningsbidrag": {
            "current": _value(gross_total, "current_period"),
            "previous": _value(gross_total, "previous_period"),
        },
        "Resultat efter skat": {
            "current": _value(result_total, "current_period"),
            "previous": _value(result_total, "previous_period"),
        },
    }

    return {
        "summary": summary,
        "comparison": comparison,
        "expense_groups": expense_groups,
        "other_income_groups": other_income_groups,
        "revenue_groups": _build_revenue_groups(accounts, revenue_total),
        "period_key_figures": period_key_figures,
    }
