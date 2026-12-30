"""Combines the output of the parser, mapper and validator into one report model.

The model is the shared data contract for the HTML dashboard (main output).
All amounts are normalised: positive result = profit, negative equity = equity
that really is negative.
"""

import re
from pathlib import Path


def _round_money(value):
    if value is None:
        return None
    return round(float(value), 2)


def _status(level, area, message, question):
    return {
        "level": level,
        "area": area,
        "message": message,
        "question": question,
    }


def _comparison_value(mapped_data, name):
    for item in mapped_data.get("comparison", []):
        if item["name"].lower() == name.lower():
            return item
    return None


def _get_change_percent(mapped_data, name):
    item = _comparison_value(mapped_data, name)

    if not item:
        return None

    return item.get("change_percent")


def _extract_date_range(label):
    if not label:
        return None

    match = re.search(r"(\d{2}\.\d{2}\.\d{2,4})\s*-\s*(\d{2}\.\d{2}\.\d{2,4})", str(label))
    if match:
        return f"{match.group(1)} - {match.group(2)}"

    return None


def _build_periods(parsed_data):
    columns = parsed_data.get("columns", {}) or {}

    def range_for(role):
        meta = columns.get(role)
        return _extract_date_range(meta.get("label")) if meta else None

    return {
        "period": parsed_data.get("period") or range_for("current_period"),
        "period_previous": range_for("previous_period"),
        "ytd": range_for("current_ytd"),
        "ytd_previous": range_for("previous_ytd"),
    }


def _build_assessment(result, safety_margin, equity, gross_profit, validation_ok, problem):
    # validation_ok is None when some checks could not be run - that is not
    # the same as failed checks.
    if validation_ok is False:
        return (
            f"Kontroltjekkene af tallene {problem}, så vurderingen er usikker. "
            "Bogholderen bør gennemgå kildefilen, før tallene bruges."
        )

    if result is None:
        return "Der mangler data til en sikker automatisk vurdering."

    if result > 0 and equity is not None and equity < 0:
        return (
            "Virksomheden har overskud, men egenkapitalen er negativ. "
            "Det bør forklares eller undersøges."
        )

    if result > 0:
        if safety_margin is not None and safety_margin > 0:
            return "Virksomheden har overskud og ligger over den beregnede nulpunktsomsætning."
        return "Virksomheden har overskud."

    if result < 0:
        if gross_profit is not None and gross_profit < 0:
            return (
                "Virksomheden har underskud, og selve driften giver tab før faste "
                "omkostninger. Kig først på priser og direkte omkostninger."
            )
        return (
            "Virksomheden har underskud år til dato. Kig først på udviklingen i "
            "omsætningen og de største omkostningsgrupper."
        )

    return "Resultatet er cirka nul. Virksomheden ligger omkring sit nulpunkt."


def _build_warnings(summary, mapped_data, validation_ok, problem):
    result = summary.get("result")
    equity = summary.get("equity")
    safety_margin = summary.get("safety_margin")
    gross_profit = summary.get("gross_profit")
    debt = summary.get("debt")
    revenue = summary.get("revenue")

    revenue_change = _get_change_percent(mapped_data, "Omsætning")
    direct_cost_change = _get_change_percent(mapped_data, "Direkte omkostninger")

    warnings = []

    if validation_ok is False:
        warnings.append(_status(
            "OBS", "Datakvalitet",
            f"Et eller flere kontroltjek af tallene {problem}.",
            "Er saldobalancen eksporteret komplet og med totaler?",
        ))
    elif validation_ok is None:
        warnings.append(_status(
            "OBS", "Datakvalitet",
            "Ikke alle kontroltjek af tallene kunne udføres.",
            "Mangler der totalrækker eller beløb i saldobalancen?",
        ))

    if result is not None and result > 0:
        warnings.append(_status(
            "OK", "Resultat",
            "Virksomheden har overskud år til dato.",
            "Er resultatet som forventet?",
        ))
    elif result is not None and result < 0:
        warnings.append(_status(
            "OBS", "Resultat",
            "Virksomheden har underskud år til dato.",
            "Hvilke omkostninger eller fald i omsætning forklarer underskuddet?",
        ))

    if gross_profit is not None and gross_profit < 0:
        warnings.append(_status(
            "OBS", "Dækningsbidrag",
            "Dækningsbidraget er negativt - salget dækker ikke de direkte omkostninger.",
            "Er priserne rigtige, og er de direkte omkostninger under kontrol?",
        ))

    if equity is not None and equity < 0:
        warnings.append(_status(
            "OBS", "Egenkapital",
            "Egenkapitalen er negativ.",
            "Skyldes det tidligere underskud, private hævninger eller noget andet?",
        ))
    elif equity is not None and equity > 0:
        warnings.append(_status(
            "OK", "Egenkapital",
            "Egenkapitalen er positiv.",
            "Er niveauet tilfredsstillende for virksomheden?",
        ))

    if safety_margin is not None and safety_margin > 0:
        warnings.append(_status(
            "OK", "Nulpunktsomsætning",
            "Omsætningen ligger over den beregnede nulpunktsomsætning.",
            "Hvor stor sikkerhedsmargin ønsker ejeren?",
        ))
    elif safety_margin is not None and safety_margin < 0:
        warnings.append(_status(
            "OBS", "Nulpunktsomsætning",
            "Omsætningen ligger under den beregnede nulpunktsomsætning.",
            "Hvor meget skal omsætningen op, eller omkostningerne ned, for at gå i nul?",
        ))

    if revenue_change is not None and revenue_change < -0.10:
        warnings.append(_status(
            "OBS", "Omsætning",
            "Omsætningen er faldet mere end 10% sammenlignet med sidste år.",
            "Er faldet forventet, sæsonbestemt eller et problem?",
        ))
    elif revenue_change is not None and revenue_change > 0.10:
        warnings.append(_status(
            "OK", "Omsætning",
            "Omsætningen er steget mere end 10% sammenlignet med sidste år.",
            "Skyldes stigningen flere kunder, højere priser eller større opgaver?",
        ))

    if direct_cost_change is not None and direct_cost_change > 0.10:
        warnings.append(_status(
            "OBS", "Direkte omkostninger",
            "Direkte omkostninger er steget mere end 10% sammenlignet med sidste år.",
            "Er materialer, fremmed arbejde eller vareforbrug blevet dyrere?",
        ))

    if debt is not None and revenue and debt > revenue * 0.5:
        warnings.append(_status(
            "OBS", "Gæld",
            "Gælden er høj i forhold til omsætningen.",
            "Er gælden normal for virksomheden, eller bør den forklares?",
        ))

    if not warnings:
        warnings.append(_status(
            "OK", "Samlet vurdering",
            "Der blev ikke fundet tydelige automatiske OBS-punkter.",
            "Bogholderen bør stadig kontrollere tallene.",
        ))

    if validation_ok is False:
        # Good news cannot be trusted when the figures do not add up.
        warnings = [warning for warning in warnings if warning["level"] != "OK"]

    return warnings


def _validation_headline(validation_ok, checks):
    failed = sum(check.get("ok") is False for check in checks)
    not_run = sum(check.get("ok") is None for check in checks)
    if failed:
        return f"ADVARSEL: {failed} af {len(checks)} kontroltjek fejlede. Tallene er usikre."
    if checks and not_run == len(checks):
        return f"ADVARSEL: Ingen af de {len(checks)} kontroltjek kunne udføres. Tallene er usikre."
    if not_run:
        return f"Kun delvist kontrolleret: {not_run} af {len(checks)} kontroltjek kunne ikke udføres."
    return f"Alle {len(checks)} kontroltjek er bestået." if validation_ok else "Tallene er ikke kontrolleret."


def build_report_model(normalized_data, mapped_data, validation_checks=None):
    validation_checks = validation_checks or []
    # True = all checks passed. False = a check failed, or none could be run.
    # None = some checks could not be run, or no checks were passed in.
    outcomes = {check.get("ok") for check in validation_checks}
    if False in outcomes or outcomes == {None}:
        validation_ok = False
    else:
        validation_ok = True if outcomes == {True} else None
    problem = "fejlede" if False in outcomes else "kunne ikke udføres"

    raw_summary = mapped_data["summary"]

    summary = {
        "revenue": _round_money(raw_summary.get("Omsætning")),
        "gross_profit": _round_money(raw_summary.get("Dækningsbidrag")),
        "result": _round_money(raw_summary.get("Resultat efter skat")),
        "break_even": _round_money(raw_summary.get("Nulpunktsomsætning")),
        "safety_margin": _round_money(raw_summary.get("Sikkerhedsmargin")),
        "debt": _round_money(raw_summary.get("Gæld")),
        "equity": _round_money(raw_summary.get("Egenkapital")),
        "assets": _round_money(raw_summary.get("Aktiver")),
        "liabilities": _round_money(raw_summary.get("Passiver")),
        "contribution_margin": raw_summary.get("Dækningsgrad"),
    }

    development_rows = []

    for name in ["Omsætning", "Direkte omkostninger", "Dækningsbidrag", "Resultat efter skat"]:
        item = _comparison_value(mapped_data, name)

        if not item:
            continue

        development_rows.append({
            "name": name,
            "current": _round_money(item.get("current_ytd")),
            "previous": _round_money(item.get("previous_ytd")),
            "change": _round_money(item.get("change")),
            "change_percent": item.get("change_percent"),
        })

    period_rows = []

    for name, values in mapped_data.get("period_key_figures", {}).items():
        period_rows.append({
            "name": name,
            "current": _round_money(values.get("current")),
            "previous": _round_money(values.get("previous")),
        })

    balance_rows = []
    if summary["assets"] is not None:
        balance_rows.append({"name": "Aktiver", "value": summary["assets"], "color": "#2563EB"})
    if summary["debt"] is not None:
        balance_rows.append({"name": "Gæld", "value": summary["debt"], "color": "#DC2626"})
    if summary["equity"] is not None:
        balance_rows.append({"name": "Egenkapital", "value": summary["equity"], "color": "#9333EA"})

    break_even_rows = []
    if summary["break_even"] is not None:
        break_even_rows = [
            {"name": "Faktisk omsætning", "value": summary["revenue"], "color": "#2563EB"},
            {"name": "Nulpunktsomsætning", "value": summary["break_even"], "color": "#F97316"},
            {
                "name": "Sikkerhedsmargin",
                "value": summary["safety_margin"],
                "color": "#6B7280" if validation_ok is False
                else "#16A34A" if (summary["safety_margin"] or 0) >= 0 else "#DC2626",
            },
        ]

    source_file = normalized_data.get("source_file")

    return {
        "meta": {
            "source_file": source_file,
            "source_name": Path(source_file).name if source_file else None,
            "sheet_name": normalized_data.get("sheet_name"),
            "account_count": len(normalized_data.get("accounts", [])),
            "total_count": len(normalized_data.get("totals", [])),
            "periods": _build_periods(normalized_data),
            "sign_convention": normalized_data.get("sign_convention"),
        },
        "summary": summary,
        "assessment": _build_assessment(
            summary["result"], summary["safety_margin"], summary["equity"],
            summary["gross_profit"], validation_ok, problem,
        ),
        "warnings": _build_warnings(summary, mapped_data, validation_ok, problem),
        "validation": {
            "ok": bool(validation_ok),
            "failed": validation_ok is False,
            "headline": _validation_headline(validation_ok, validation_checks),
            "checks": validation_checks,
        },
        "revenue_groups": mapped_data.get("revenue_groups", []),
        "expense_groups": mapped_data.get("expense_groups", []),
        "other_income_groups": mapped_data.get("other_income_groups", []),
        "development_rows": development_rows,
        "period_rows": period_rows,
        "balance_rows": balance_rows,
        "break_even_rows": break_even_rows,
    }
