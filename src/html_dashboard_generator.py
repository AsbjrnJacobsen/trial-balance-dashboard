from pathlib import Path
import html
import math

from dashboard_styles import CSS


COLORS = [
    "#2563EB",
    "#16A34A",
    "#F97316",
    "#9333EA",
    "#DC2626",
    "#0891B2",
    "#CA8A04",
    "#4B5563",
]

REFERENCE_COLOR = "#D1D5DB"


def _escape(value):
    return html.escape(str(value)) if value is not None else ""


def _format_money(value):
    # Whole kroner in the display - decimals are noise for these readers.
    # The Excel control output keeps full precision.
    if value is None:
        return "-"

    formatted = f"{float(value):,.0f}".replace(",", ".")

    if formatted == "-0":
        formatted = "0"

    return f"{formatted} kr."


def _format_percent(value):
    if value is None:
        return "-"

    return f"{float(value) * 100:.1f}".replace(".", ",") + "%"


def _format_milestone(value):
    value = float(value)
    sign = "-" if value < 0 else ""
    abs_value = abs(value)

    if abs_value >= 1_000_000:
        if abs_value % 1_000_000 == 0:
            return f"{sign}{int(abs_value / 1_000_000)}M"

        text = f"{abs_value / 1_000_000:.1f}".replace(".", ",")
        return f"{sign}{text}M"

    if abs_value >= 1_000:
        return f"{sign}{int(abs_value / 1_000)}k"

    return f"{sign}{int(abs_value)}"


def _nice_step(max_abs):
    if max_abs <= 0:
        return 1
    if max_abs <= 100_000:
        return 25_000
    if max_abs <= 250_000:
        return 50_000
    if max_abs <= 1_000_000:
        return 250_000
    if max_abs <= 3_000_000:
        return 500_000
    if max_abs <= 10_000_000:
        return 1_000_000

    magnitude = 10 ** int(math.floor(math.log10(max_abs)))
    return magnitude


def _axis_upper(max_abs):
    # End point of the axis. Shared by ticks and bars, so they use one scale.
    step = _nice_step(max_abs)
    return math.ceil(max_abs / step) * step


def _axis_ticks(max_abs, has_negative):
    if max_abs <= 0:
        return []

    step = _nice_step(max_abs)
    upper = _axis_upper(max_abs)

    values = []

    if has_negative:
        current = -upper
        while current <= upper:
            values.append(current)
            current += step
    else:
        current = 0
        while current <= upper:
            values.append(current)
            current += step

    ticks = []

    for value in values:
        if has_negative:
            left = 50 + (value / upper * 50)
        else:
            left = value / upper * 100

        if 0 <= left <= 100:
            ticks.append({
                "value": value,
                "left": left,
                "label": _format_milestone(value),
                "is_zero": abs(value) < 0.01,
            })

    return ticks


def _axis_html(max_abs, has_negative):
    parts = ['<div class="axis-row">']

    for tick in _axis_ticks(max_abs, has_negative):
        css_class = "axis-tick zero" if tick["is_zero"] else "axis-tick"
        parts.append(
            f'<span class="{css_class}" style="left: {tick["left"]:.4f}%;">{_escape(tick["label"])}</span>'
        )

    parts.append("</div>")
    return "\n".join(parts)


def _milestone_lines(max_abs, has_negative):
    parts = []

    for tick in _axis_ticks(max_abs, has_negative):
        css_class = "milestone-line zero" if tick["is_zero"] else "milestone-line"
        parts.append(
            f'<span class="{css_class}" style="left: {tick["left"]:.4f}%;"></span>'
        )

    return "\n".join(parts)


def _bar_width(value, max_abs, has_negative):
    if not max_abs:
        return 0

    upper = _axis_upper(max_abs)

    if has_negative:
        return min(abs(float(value)) / upper * 50, 50)

    return min(abs(float(value)) / upper * 100, 100)


def _card(title, formatted_value, description, css_class=""):
    return f"""
    <div class="card {css_class}">
        <div class="card-label">{_escape(title)}</div>
        <div class="card-value">{_escape(formatted_value)}</div>
        <div class="card-description">{_escape(description)}</div>
    </div>
    """


def _money_card(title, value, description, css_class=""):
    return _card(title, _format_money(value), description, css_class)


def _percent_card(title, value, description, css_class=""):
    return _card(title, _format_percent(value), description, css_class)


def _signed_bar(value, color, max_abs, has_negative):
    value = value or 0
    width = _bar_width(value, max_abs, has_negative)
    milestone_html = _milestone_lines(max_abs, has_negative)

    if has_negative:
        if value < 0:
            style = f"right: 50%; width: {width}%; background: {color};"
            side_class = "bar-negative"
        else:
            style = f"left: 50%; width: {width}%; background: {color};"
            side_class = "bar-positive"
    else:
        style = f"left: 0%; width: {width}%; background: {color};"
        side_class = "bar-positive bar-full"

    return f"""
    <div class="bar-area">
        {milestone_html}
        <div class="bar {side_class}" style="{style}"></div>
    </div>
    """


# Shown instead of "Forbedret" and "Forværret" when a check of the figures failed.
UNCERTAIN = {"text": "Usikkert", "class": "neutral"}


def _comparison_status(name, current, previous):
    if current is None or previous is None:
        return {"text": "Ingen sammenligning", "class": "neutral"}

    current = float(current)
    previous = float(previous)

    if abs(current - previous) < 0.01:
        return {"text": "Uændret", "class": "neutral"}

    lower_is_good = str(name).lower() in {
        "direkte omkostninger",
        "omkostninger",
        "gæld",
    }

    if lower_is_good:
        improved = current < previous
    else:
        improved = current > previous

    return {
        "text": "Forbedret" if improved else "Forværret",
        "class": "good" if improved else "bad",
    }


def _metadata_bar(report):
    meta = report.get("meta", {})
    periods = meta.get("periods", {}) or {}

    items = []

    if periods.get("period"):
        items.append(("Periode", periods["period"]))
    if periods.get("ytd"):
        items.append(("År til dato", periods["ytd"]))
    if meta.get("source_name"):
        items.append(("Kilde", meta["source_name"]))

    chips = []

    for label, value in items:
        chips.append(f"""
        <span class="meta-chip">
            <strong>{_escape(label)}:</strong> {_escape(value)}
        </span>
        """)

    return f"""
    <div class="top-actions">
        <div class="meta-row">
            {''.join(chips)}
        </div>

        <button class="print-button" type="button" onclick="window.print()">Print / gem som PDF</button>
    </div>
    """


def _validation_banner(report):
    validation = report.get("validation") or {}
    checks = validation.get("checks") or []

    if not checks:
        return ""

    if validation.get("ok"):
        names = ", ".join(check["name"] for check in checks)
        return f"""
        <div class="validation-banner ok">
            <strong>Tallene er kontrolleret:</strong> {_escape(names)} - alle tjek bestået.
        </div>
        """

    failed = [check for check in checks if check.get("ok") is False]
    not_run = [check for check in checks if check.get("ok") is None]
    items = "".join(
        f"<li>{_escape(check['name'])}: {_escape(check['detail'])}</li>" for check in failed + not_run
    )

    if not failed:
        return f"""
        <div class="validation-banner {"bad" if validation["failed"] else "partial"}">
            <strong>{_escape(validation["headline"])}</strong>
            <ul>{items}</ul>
        </div>
        """

    return f"""
    <div class="validation-banner bad">
        <strong>Advarsel: {len(failed)} kontroltjek fejlede.</strong>
        Tallene i dette dashboard kan være misvisende og bør efterses af bogholderen.
        <ul>{items}</ul>
    </div>
    """


def _executive_items(report):
    summary = report["summary"]
    warnings = report.get("warnings", [])
    obs_warnings = [warning for warning in warnings if warning.get("level") == "OBS"]

    items = []

    if (report.get("validation") or {}).get("failed"):
        return [{
            "title": "Tallene er usikre",
            "text": report["assessment"],
            "class": "bad",
        }]

    if summary["result"] is not None and summary["result"] > 0:
        items.append({
            "title": "Virksomheden tjener penge",
            "text": f"Resultat efter skat er {_format_money(summary['result'])}",
            "class": "good",
        })
    elif summary["result"] is not None and summary["result"] < 0:
        items.append({
            "title": "Virksomheden har underskud",
            "text": f"Resultat efter skat er {_format_money(summary['result'])}",
            "class": "bad",
        })

    if summary["safety_margin"] is not None and summary["safety_margin"] > 0:
        items.append({
            "title": "Omsætningen er over nulpunktet",
            "text": f"Sikkerhedsmarginen er {_format_money(summary['safety_margin'])}",
            "class": "good",
        })
    elif summary["safety_margin"] is not None and summary["safety_margin"] < 0:
        items.append({
            "title": "Omsætningen er under nulpunktet",
            "text": f"Sikkerhedsmarginen er {_format_money(summary['safety_margin'])}",
            "class": "bad",
        })

    if summary["equity"] is not None and summary["equity"] < 0:
        items.append({
            "title": "Egenkapitalen bør forklares",
            "text": f"Egenkapitalen er {_format_money(summary['equity'])}",
            "class": "bad",
        })

    if obs_warnings:
        first_obs = obs_warnings[0]
        items.append({
            "title": f"Kig først på: {first_obs['area']}",
            "text": first_obs["message"],
            "class": "warning",
        })

    return items[:4]


def _executive_summary(report):
    cards = []

    for item in _executive_items(report):
        cards.append(f"""
        <div class="exec-card {item["class"]}">
            <div class="exec-title">{_escape(item["title"])}</div>
            <div class="exec-text">{_escape(item["text"])}</div>
        </div>
        """)

    return f"""
    <section class="section executive-section">
        <div class="section-header">
            <div>
                <h2>Hvad bør kunden kigge på først?</h2>
                <div class="section-subtitle">Kort prioritering baseret på de vigtigste tal og OBS-punkter.</div>
            </div>
        </div>

        <div class="exec-grid">
            {''.join(cards)}
        </div>
    </section>
    """


def _comparison_legend(rows, previous_label):
    items = []

    for index, row in enumerate(rows):
        color = row.get("color") or COLORS[index % len(COLORS)]
        items.append(
            f'<span><i style="background: {color};"></i>{_escape(row["name"])}</span>'
        )

    items.append(
        f'<span><i class="legend-reference"></i>{_escape(previous_label)}</span>'
    )

    return f'<div class="legend category-legend">{"".join(items)}</div>'



def _chart_explanation(title):
    explanations = {
        "Udvikling ÅTD": (
            "Grafen sammenligner år-til-dato med samme periode sidste år. "
            "Farvet søjle viser den aktuelle periode, mens grå viser referenceperioden. "
            "For omsætning, dækningsbidrag og resultat er højere normalt bedre. "
            "For direkte omkostninger er lavere normalt bedre."
        ),
        "Udvikling periode": (
            "Grafen viser den aktuelle periode mod samme periode sidste år. "
            "Negative værdier vises til venstre for nulpunktet. "
            "Det gør det tydeligt, om en post er vendt fra underskud til overskud eller omvendt."
        ),
        "Nulpunktsomsætning": (
            "Nulpunktsomsætningen viser cirka hvor meget virksomheden skal omsætte for at gå i nul. "
            "Sikkerhedsmarginen viser afstanden mellem faktisk omsætning og nulpunktet."
        ),
        "Balance": (
            "Balancen viser hvad virksomheden ejer (aktiver), og hvordan det er "
            "finansieret: aktiver = gæld + egenkapital. "
            "Negativ egenkapital vises til venstre for nulpunktet og bør normalt forklares."
        ),
        "Omkostninger": (
            "Grafen viser hvilke omkostningsgrupper der fylder mest. "
            "De største poster er typisk de første steder, man bør undersøge ved faldende indtjening."
        ),
    }

    text = explanations.get(title)

    if not text:
        return ""

    return f"""
    <div class="chart-explanation">
        <strong>Sådan læses grafen:</strong> {_escape(text)}
    </div>
    """


def _chart_takeaway(title, rows):
    if not rows:
        return ""

    if title == "Nulpunktsomsætning":
        values = {row["name"]: row.get("value") for row in rows}
        revenue = values.get("Faktisk omsætning")
        break_even = values.get("Nulpunktsomsætning")
        margin = values.get("Sikkerhedsmargin")

        if revenue is not None and break_even is not None and margin is not None:
            if margin >= 0:
                text = (
                    f"Faktisk omsætning ligger {_format_money(margin)} over den beregnede nulpunktsomsætning."
                )
                css_class = "good"
            else:
                text = (
                    f"Faktisk omsætning ligger {_format_money(abs(margin))} under den beregnede nulpunktsomsætning."
                )
                css_class = "bad"

            return f'<div class="chart-takeaway {css_class}">{_escape(text)}</div>'

    if title == "Balance":
        equity_row = next((row for row in rows if row["name"] == "Egenkapital"), None)

        if equity_row and equity_row.get("value") is not None and equity_row["value"] < 0:
            text = "Egenkapitalen er negativ og bør forklares."
            return f'<div class="chart-takeaway bad">{_escape(text)}</div>'

    if title == "Omkostninger":
        sorted_rows = sorted(rows, key=lambda row: row.get("value") or 0, reverse=True)
        top = sorted_rows[0]

        text = f"Største omkostningsgruppe er {top['name']} med {_format_money(top.get('value'))}"
        return f'<div class="chart-takeaway neutral">{_escape(text)}</div>'

    return ""


def _comparison_takeaway(title, rows):
    if not rows:
        return ""

    if all(None in (row.get("current"), row.get("previous")) for row in rows):
        return '<div class="chart-takeaway neutral">Der er ingen tal at sammenligne med.</div>'

    bad = []
    good = []

    for row in rows:
        status = _comparison_status(row["name"], row.get("current"), row.get("previous"))
        if status["class"] == "bad":
            bad.append(row["name"])
        elif status["class"] == "good":
            good.append(row["name"])

    if bad:
        text = "Vigtigste forværringer: " + ", ".join(bad[:3]) + "."
        return f'<div class="chart-takeaway bad">{_escape(text)}</div>'

    if good:
        text = "Vigtigste forbedringer: " + ", ".join(good[:3]) + "."
        return f'<div class="chart-takeaway good">{_escape(text)}</div>'

    return '<div class="chart-takeaway neutral">Der er ingen tydelig ændring i de viste nøgletal.</div>'




def _single_bar_chart(title, rows, uncertain=False):
    values = [row["value"] or 0 for row in rows]
    max_abs = max([abs(v) for v in values] or [1])
    has_negative = any(v < 0 for v in values)

    explanation_html = _chart_explanation(title)
    takeaway_html = "" if uncertain else _chart_takeaway(title, rows)

    parts = [f"""
    <section class="section">
        <h2>{_escape(title)}</h2>
        {explanation_html}
        {takeaway_html}
        {_axis_html(max_abs, has_negative)}
        <div class="single-chart separated-chart">
    """]

    for index, row in enumerate(rows):
        value = row["value"]
        color = row.get("color") or COLORS[index % len(COLORS)]

        parts.append(f"""
        <div class="bar-row chart-item" style="--category-color: {color};">
            <div class="bar-label">
                <span class="category-dot" style="background: {color};"></span>
                <span>{_escape(row["name"])}</span>
            </div>
            {_signed_bar(value, color, max_abs, has_negative)}
            <div class="bar-value">{_format_money(value)}</div>
        </div>
        """)

    parts.append("""
        </div>
    </section>
    """)

    return "\n".join(parts)


def _comparison_bar_chart(title, rows, current_label, previous_label, uncertain=False):
    all_values = []

    for row in rows:
        all_values.append(row.get("current") or 0)
        all_values.append(row.get("previous") or 0)

    max_abs = max([abs(v) for v in all_values] or [1])
    has_negative = any(v < 0 for v in all_values)
    legend_html = _comparison_legend(rows, previous_label)
    explanation_html = _chart_explanation(title)
    takeaway_html = "" if uncertain else _comparison_takeaway(title, rows)

    parts = [f"""
    <section class="section">
        <div class="section-header">
            <div>
                <h2>{_escape(title)}</h2>
                <div class="section-subtitle">Farverne viser nøgletalskategori. Grå søjle er referenceperioden.</div>
            </div>
            {legend_html}
        </div>
        {explanation_html}
        {takeaway_html}
        {_axis_html(max_abs, has_negative)}
        <div class="comparison-chart separated-chart">
    """]

    for index, row in enumerate(rows):
        name = row["name"]
        current = row.get("current")
        previous = row.get("previous")
        color = row.get("color") or COLORS[index % len(COLORS)]
        status = UNCERTAIN if uncertain else _comparison_status(name, current, previous)

        parts.append(f"""
        <div class="comparison-group chart-card" style="--category-color: {color};">
            <div class="comparison-title-row">
                <div class="comparison-title">
                    <span class="category-dot" style="background: {color};"></span>
                    <span>{_escape(name)}</span>
                </div>
                <span class="comparison-status {status["class"]}">{_escape(status["text"])}</span>
            </div>

            <div class="comparison-line">
                <div class="comparison-label">{_escape(current_label)}</div>
                {_signed_bar(current, color, max_abs, has_negative)}
                <div class="bar-value">{_format_money(current)}</div>
            </div>

            <div class="comparison-line">
                <div class="comparison-label">{_escape(previous_label)}</div>
                {_signed_bar(previous, REFERENCE_COLOR, max_abs, has_negative)}
                <div class="bar-value">{_format_money(previous)}</div>
            </div>
        </div>
        """)

    parts.append("""
        </div>
    </section>
    """)

    return "\n".join(parts)


def _warning_sort_key(warning):
    level = warning.get("level", "")
    if level == "OBS":
        return 0
    if level == "OK":
        return 1
    return 2


def _warnings_table(warnings):
    rows = []

    for warning in sorted(warnings, key=_warning_sort_key):
        level = warning["level"]
        css_class = "ok" if level == "OK" else "obs"

        rows.append(f"""
        <tr>
            <td><span class="badge {css_class}">{_escape(level)}</span></td>
            <td>{_escape(warning["area"])}</td>
            <td>{_escape(warning["message"])}</td>
            <td>{_escape(warning["question"])}</td>
        </tr>
        """)

    return f"""
    <section class="section">
        <h2>OBS-punkter</h2>
        <table>
            <thead>
                <tr>
                    <th>Status</th>
                    <th>Område</th>
                    <th>Forklaring</th>
                    <th>Forslag til spørgsmål</th>
                </tr>
            </thead>
            <tbody>
                {''.join(rows)}
            </tbody>
        </table>
    </section>
    """


def _expense_rows(report):
    rows = []

    for index, item in enumerate(report["expense_groups"]):
        rows.append({
            "name": item["name"],
            "value": item.get("current_ytd"),
            "color": COLORS[index % len(COLORS)],
        })

    return rows


def _styles():
    return CSS


def _header_subtitle(report):
    periods = (report.get("meta", {}).get("periods") or {})

    parts = []

    if periods.get("period"):
        parts.append(f"Saldobalance for perioden {periods['period']}.")
    if periods.get("ytd"):
        comparison = f" sammenlignet med {periods['ytd_previous']}" if periods.get("ytd_previous") else ""
        parts.append(f"År til dato dækker {periods['ytd']}{comparison}.")

    if (report.get("validation") or {}).get("ok"):
        parts.append("Tallene er kontrolleret automatisk, men bør efterses af bogholderen.")
    else:
        parts.append("Tallene bør efterses af bogholderen.")

    return " ".join(parts)


def _sign_class(value):
    if value is None:
        return ""
    return "positive" if value >= 0 else "negative"


def _period_label(periods, key, fallback):
    value = periods.get(key)
    return f"{fallback} ({value})" if value else fallback


def generate_html_dashboard(report, output_path="output/dashboards/regnskab_dashboard.html"):
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    summary = report["summary"]
    periods = (report.get("meta", {}).get("periods") or {})

    # Figures that failed a check are shown without judging them.
    uncertain = report["validation"]["failed"]

    result_class, safety_class, equity_class = (
        "" if uncertain else _sign_class(summary[name]) for name in ("result", "safety_margin", "equity")
    )

    if summary["result"] is None:
        result_description = "Tallet mangler i saldobalancen."
    elif uncertain:
        result_description = "Bundlinjen. Tallet er usikkert, se advarslen øverst."
    elif summary["result"] >= 0:
        result_description = "Bundlinjen: det virksomheden har tjent efter alle omkostninger."
    else:
        result_description = "Bundlinjen: negativt tal betyder underskud."

    break_even_section = ""
    if report.get("break_even_rows"):
        break_even_section = _single_bar_chart("Nulpunktsomsætning", report["break_even_rows"], uncertain)

    balance_section = ""
    if report.get("balance_rows"):
        balance_section = _single_bar_chart("Balance", report["balance_rows"], uncertain)

    expense_section = ""
    if report.get("expense_groups"):
        expense_section = _single_bar_chart("Omkostninger", _expense_rows(report), uncertain)

    html_content = f"""<!doctype html>
<html lang="da">
<head>
    <meta charset="utf-8">
    <title>Regnskabsoverblik</title>
    <style>
        {_styles()}
    </style>
</head>
<body>
    <main class="page">
        <header>
            <h1>Regnskabsoverblik</h1>
            <div class="subtitle">{_escape(_header_subtitle(report))}</div>
        </header>

        {_metadata_bar(report)}

        {_validation_banner(report)}

        <section class="cards">
            {_money_card("Omsætning", summary["revenue"], "Det virksomheden har solgt for år til dato.")}
            {_money_card("Dækningsbidrag", summary["gross_profit"], "Det der er tilbage af salget, når varer og direkte omkostninger er betalt.")}
            {_money_card("Resultat efter skat", summary["result"], result_description, result_class)}
            {_money_card("Nulpunktsomsætning", summary["break_even"], "Cirka så meget skal der sælges for, før virksomheden går i nul.")}
            {_money_card("Sikkerhedsmargin", summary["safety_margin"], "Så langt er salget fra nulpunktet. Negativt tal = under nulpunktet.", safety_class)}
            {_money_card("Gæld", summary["debt"], "Det virksomheden skylder væk i alt.")}
            {_money_card("Egenkapital", summary["equity"], "Virksomhedens egne penge. Negativ egenkapital bør forklares.", equity_class)}
            {_percent_card("Dækningsgrad", summary["contribution_margin"], "Hvor mange øre af hver salgskrone der er tilbage efter direkte omkostninger.")}
        </section>

        {_executive_summary(report)}

        <section class="section">
            <h2>Kort vurdering</h2>
            <div class="assessment">{_escape(report["assessment"])}</div>
        </section>

        {_warnings_table(report["warnings"])}

        {_comparison_bar_chart(
            "Udvikling ÅTD",
            report["development_rows"],
            _period_label(periods, "ytd", "I år"),
            _period_label(periods, "ytd_previous", "Sidste år"),
            uncertain,
        )}

        {_comparison_bar_chart(
            "Udvikling periode",
            report["period_rows"],
            _period_label(periods, "period", "Perioden i år"),
            _period_label(periods, "period_previous", "Samme periode sidste år"),
            uncertain,
        )}

        {break_even_section}

        {balance_section}

        {expense_section}

        <footer class="page-footer">
            Kilde: {_escape(report.get("meta", {}).get("source_name") or "-")} ·
            {_escape(report.get("meta", {}).get("account_count"))} kontolinjer ·
            {_escape(report.get("meta", {}).get("total_count"))} totalrækker
        </footer>
    </main>
</body>
</html>
"""

    output_file.write_text(html_content, encoding="utf-8")
    return output_file
