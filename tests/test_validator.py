"""Consistency checks: the control totals in the file must be recomputed."""

import copy

from validator import validate_normalized_data, validation_passed


def test_all_checks_pass_for_grouped_fixture(normalized_grouped):
    checks = validate_normalized_data(normalized_grouped)

    assert len(checks) == 4
    assert validation_passed(checks)


def test_check_names(normalized_grouped):
    names = {check["name"] for check in validate_normalized_data(normalized_grouped)}
    assert names == {"Nulkontrol", "Balance", "Dækningsbidrag", "Resultat-efterregning"}


def test_tampered_account_fails_result_check(normalized_grouped):
    tampered = copy.deepcopy(normalized_grouped)

    for account in tampered["accounts"]:
        if account["block"] == "resultat":
            account["current_ytd"] = (account["current_ytd"] or 0) + 10000.0
            break

    checks = validate_normalized_data(tampered)
    result_check = next(c for c in checks if c["name"] == "Resultat-efterregning")

    assert not result_check["ok"]
    assert not validation_passed(checks)


def test_tampered_balance_fails_balance_check(normalized_grouped):
    tampered = copy.deepcopy(normalized_grouped)

    assets = next(t for t in tampered["totals"] if t["name"].lower() == "aktiver i alt")
    assets["current_ytd"] = (assets["current_ytd"] or 0) + 5000.0

    checks = validate_normalized_data(tampered)
    balance_check = next(c for c in checks if c["name"] == "Balance")

    assert not balance_check["ok"]
