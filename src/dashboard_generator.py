from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.marker import DataPoint
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter


def _money_format():
    return '#,##0.00 "kr."'


def _percent_format():
    return '0.0%'


def _round_money(value):
    if value is None:
        return None
    return round(float(value), 2)


CHART_COLORS = [
    "2563EB",  # blue
    "16A34A",  # green
    "F97316",  # orange
    "9333EA",  # purple
    "DC2626",  # red
    "0891B2",  # cyan
    "CA8A04",  # yellow/brown
    "4B5563",  # grey
]

LIGHT_CHART_COLORS = {
    "2563EB": "DBEAFE",
    "16A34A": "DCFCE7",
    "F97316": "FFEDD5",
    "9333EA": "F3E8FF",
    "DC2626": "FEE2E2",
    "0891B2": "CFFAFE",
    "CA8A04": "FEF3C7",
    "4B5563": "E5E7EB",
}

REFERENCE_COLOR = "D1D5DB"
REFERENCE_BORDER = "6B7280"
POSITIVE_COLOR = "DCFCE7"
NEGATIVE_COLOR = "FEE2E2"
NEUTRAL_COLOR = "FEF3C7"


def _color_for_index(index):
    return CHART_COLORS[index % len(CHART_COLORS)]


def _light_fill_color(hex_color):
    return LIGHT_CHART_COLORS.get(hex_color, "F3F4F6")


def _write_color_cell(sheet, row, col, color, text=None):
    cell = sheet.cell(row=row, column=col)

    if text is not None:
        cell.value = text

    cell.fill = PatternFill("solid", fgColor=color)

    if color in [
        "D1D5DB", "E5E7EB", "DBEAFE", "DCFCE7",
        "FFEDD5", "F3E8FF", "FEE2E2", "CFFAFE", "FEF3C7"
    ]:
        cell.font = Font(bold=True, color="111827")
    else:
        cell.font = Font(bold=True, color="FFFFFF")


def _apply_row_category_color(sheet, row, color, columns):
    # Exact 1:1 category color in table cells that correspond to chart bars
    for col in columns:
        existing_value = sheet.cell(row=row, column=col).value
        _write_color_cell(sheet, row, col, color, existing_value)


def _apply_chart_point_colors(chart, colors, use_light_for_second_series=True):
    for series_index, series in enumerate(chart.series):
        series.data_points = []
        series.invertIfNegative = False

        for point_index, color in enumerate(colors):
            point = DataPoint(idx=point_index)

            if series_index == 0:
                fill_color = color
            elif use_light_for_second_series:
                fill_color = _light_fill_color(color)
            else:
                fill_color = color

            point.graphicalProperties.solidFill = fill_color
            point.graphicalProperties.line.solidFill = fill_color
            series.data_points.append(point)


def _apply_chart_current_vs_reference_colors(chart, category_colors):
    for series_index, series in enumerate(chart.series):
        series.data_points = []
        series.invertIfNegative = False

        for point_index, color in enumerate(category_colors):
            point = DataPoint(idx=point_index)

            if series_index == 0:
                fill_color = color
                line_color = color
            else:
                fill_color = REFERENCE_COLOR
                line_color = REFERENCE_BORDER

            point.graphicalProperties.solidFill = fill_color
            point.graphicalProperties.line.solidFill = line_color
            series.data_points.append(point)


def _chart_anchor(sheet, start_col, gap=3):
    return f"{start_col}{sheet.max_row + gap}"


def _style_title(cell):
    cell.font = Font(size=22, bold=True, color="111827")


def _style_subtitle(cell):
    cell.font = Font(size=12, italic=True, color="374151")


def _style_header(cell):
    cell.font = Font(bold=True, color="111827")
    cell.fill = PatternFill("solid", fgColor="E5E7EB")
    cell.alignment = Alignment(horizontal="center", vertical="center")


def _style_section(cell):
    cell.font = Font(size=14, bold=True, color="111827")
    cell.fill = PatternFill("solid", fgColor="E5E7EB")


def _style_positive(cell):
    cell.fill = PatternFill("solid", fgColor=POSITIVE_COLOR)


def _style_negative(cell):
    cell.fill = PatternFill("solid", fgColor=NEGATIVE_COLOR)


def _style_neutral(cell):
    cell.fill = PatternFill("solid", fgColor=NEUTRAL_COLOR)


def _apply_status_fill(cell):
    value = str(cell.value).lower() if cell.value is not None else ""

    if any(word in value for word in ["ok", "forbedret", "overskud", "positiv", "over nulpunkt"]):
        _style_positive(cell)
    elif any(word in value for word in ["forværret", "underskud", "negativ", "obs", "under nulpunkt"]):
        _style_negative(cell)
    else:
        _style_neutral(cell)


def _apply_change_fill(cell, status):
    status_value = str(status).lower() if status is not None else ""

    if any(word in status_value for word in ["forbedret", "overskud", "positiv", "ok"]):
        _style_positive(cell)
    elif any(word in status_value for word in ["forværret", "underskud", "negativ", "obs"]):
        _style_negative(cell)
    else:
        _style_neutral(cell)


def _auto_width(sheet):
    for column in sheet.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)

        for cell in column:
            if cell.value is not None:
                max_length = max(max_length, len(str(cell.value)))

        sheet.column_dimensions[column_letter].width = min(max_length + 3, 60)


def _apply_base_style(sheet):
    thin_border = Border(
        left=Side(style="thin", color="E5E7EB"),
        right=Side(style="thin", color="E5E7EB"),
        top=Side(style="thin", color="E5E7EB"),
        bottom=Side(style="thin", color="E5E7EB")
    )

    for row_cells in sheet.iter_rows():
        for cell in row_cells:
            cell.border = thin_border
            cell.alignment = Alignment(vertical="top")

    _auto_width(sheet)


def _difference(current, previous):
    """Change and relative change; None when either value is missing in the file."""
    if current is None or previous is None:
        return None, None

    change = _round_money(current - previous)
    return change, (change / abs(previous) if previous else None)


def _change_text(current, previous, higher_is_good=True):
    if current is None or previous is None:
        return "Ingen sammenligning"

    current = float(current)
    previous = float(previous)

    if previous == 0:
        return "Nyt / ingen sidste år"

    diff = current - previous

    if abs(diff) < 0.01:
        return "Uændret"

    if higher_is_good:
        return "Forbedret" if diff > 0 else "Forværret"

    return "Forbedret" if diff < 0 else "Forværret"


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


def _write_title(sheet, title, subtitle):
    sheet["A1"] = title
    _style_title(sheet["A1"])

    sheet["A2"] = subtitle
    _style_subtitle(sheet["A2"])


def _format_money_columns(sheet, min_row, min_col, max_col):
    for row_cells in sheet.iter_rows(min_row=min_row, min_col=min_col, max_col=max_col):
        for cell in row_cells:
            cell.number_format = _money_format()


def generate_dashboard(parsed_data, mapped_data, output_path="output/dashboards/regnskab_dashboard.xlsx"):
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    customer_sheet = wb.active
    customer_sheet.title = "Kundeoverblik"

    revenue_sheet = wb.create_sheet("Omsætning")
    development_sheet = wb.create_sheet("Udvikling ÅTD")
    period_development_sheet = wb.create_sheet("Udvikling periode")
    break_even_sheet = wb.create_sheet("Nulpunktsomsætning")
    expenses_sheet = wb.create_sheet("Omkostninger")
    balance_sheet = wb.create_sheet("Balance")
    warnings_sheet = wb.create_sheet("OBS-punkter")
    totals_sheet = wb.create_sheet("Totalrækker")
    accounts_sheet = wb.create_sheet("Kontolinjer")

    summary = mapped_data["summary"]

    revenue = _round_money(summary.get("Omsætning"))
    gross_profit = _round_money(summary.get("Dækningsbidrag"))
    result = _round_money(summary.get("Resultat efter skat"))
    debt = _round_money(summary.get("Gæld"))
    equity = _round_money(summary.get("Egenkapital"))
    assets = _round_money(summary.get("Aktiver"))
    liabilities = _round_money(summary.get("Passiver"))

    break_even = _round_money(summary.get("Nulpunktsomsætning"))
    safety_margin = _round_money(summary.get("Sikkerhedsmargin"))
    contribution_margin = summary.get("Dækningsgrad")

    # ------------------------------------------------------------------
    # Customer overview
    # ------------------------------------------------------------------
    _write_title(
        customer_sheet,
        "Kundeoverblik",
        "Kort svar på: går virksomheden godt, og hvad bør ejeren kigge på først?"
    )

    customer_sheet["A4"] = "Nøgletal"
    customer_sheet["B4"] = "Beløb"
    customer_sheet["C4"] = "Hvad betyder det?"

    for cell in customer_sheet[4]:
        _style_header(cell)

    customer_rows = [
        ("Omsætning", revenue, "Hvor meget virksomheden har solgt for år til dato."),
        ("Dækningsbidrag", gross_profit, "Det der er tilbage efter direkte omkostninger."),
        ("Resultat efter skat", result, "Bundlinjen. Positivt tal betyder overskud."),
        ("Nulpunktsomsætning", break_even, "Ca. hvor meget der skal omsættes for at gå i nul."),
        ("Sikkerhedsmargin", safety_margin, "Hvor meget omsætningen ligger over/under nulpunktet."),
        ("Gæld", debt, "Samlet gæld vist som positivt beløb."),
        ("Egenkapital", equity, "Negativ egenkapital bør forklares eller undersøges."),
    ]

    row = 5
    for name, amount, explanation in customer_rows:
        customer_sheet.cell(row=row, column=1).value = name
        customer_sheet.cell(row=row, column=2).value = amount
        customer_sheet.cell(row=row, column=3).value = explanation

        customer_sheet.cell(row=row, column=1).font = Font(bold=True)
        customer_sheet.cell(row=row, column=2).font = Font(bold=True)
        customer_sheet.cell(row=row, column=2).number_format = _money_format()
        customer_sheet.cell(row=row, column=3).alignment = Alignment(wrap_text=True, vertical="top")

        if amount is None:
            row += 1
            continue

        if name == "Resultat efter skat":
            _style_positive(customer_sheet.cell(row=row, column=2)) if amount > 0 else _style_negative(customer_sheet.cell(row=row, column=2))

        if name == "Egenkapital":
            _style_negative(customer_sheet.cell(row=row, column=2)) if amount < 0 else _style_positive(customer_sheet.cell(row=row, column=2))

        if name == "Sikkerhedsmargin":
            _style_positive(customer_sheet.cell(row=row, column=2)) if amount > 0 else _style_negative(customer_sheet.cell(row=row, column=2))

        row += 1

    customer_sheet["A14"] = "For hver 100 kr. i omsætning"
    _style_section(customer_sheet["A14"])

    # From the comparison, because the group can also be called "Vareforbrug".
    direct_item = _comparison_value(mapped_data, "Direkte omkostninger") or {}
    direct_costs = direct_item.get("current_ytd")

    direct_per_100, gross_per_100, result_per_100 = (
        amount / revenue if revenue and amount is not None else None
        for amount in (direct_costs, gross_profit, result)
    )

    customer_sheet["A15"] = "Direkte omkostninger"
    customer_sheet["B15"] = direct_per_100
    customer_sheet["C15"] = "Andel af omsætningen der går til direkte omkostninger."

    customer_sheet["A16"] = "Dækningsbidrag"
    customer_sheet["B16"] = gross_per_100
    customer_sheet["C16"] = "Andel af omsætningen der er tilbage efter direkte omkostninger."

    customer_sheet["A17"] = "Resultat"
    customer_sheet["B17"] = result_per_100
    customer_sheet["C17"] = "Andel af omsætningen der ender som overskud."

    for percent_row in range(15, 18):
        customer_sheet.cell(row=percent_row, column=2).number_format = _percent_format()
        customer_sheet.cell(row=percent_row, column=3).alignment = Alignment(wrap_text=True, vertical="top")

    customer_sheet["A20"] = "Kort vurdering"
    _style_section(customer_sheet["A20"])

    if result is None:
        assessment = "Der mangler nok data til en sikker automatisk vurdering."
    elif result > 0 and safety_margin is not None and safety_margin > 0 and equity is not None and equity < 0:
        assessment = "Virksomheden har overskud og ligger over nulpunktet, men egenkapitalen er negativ. Det bør forklares eller undersøges."
    elif result > 0 and safety_margin is not None and safety_margin > 0:
        assessment = "Virksomheden har overskud og ligger over den beregnede nulpunktsomsætning."
    elif result < 0:
        assessment = "Virksomheden har underskud. Kig først på udvikling i omsætning og de største omkostninger."
    else:
        assessment = "Der mangler nok data til en sikker automatisk vurdering."

    customer_sheet["A21"] = assessment
    customer_sheet["A21"].alignment = Alignment(wrap_text=True, vertical="top")

    customer_sheet["A23"] = "Vigtigste OBS-punkter"
    _style_section(customer_sheet["A23"])

    quick_warnings = []

    revenue_change = _get_change_percent(mapped_data, "Omsætning")
    direct_cost_change = _get_change_percent(mapped_data, "Direkte omkostninger")

    if result is not None and result > 0:
        quick_warnings.append(("OK", "Virksomheden har overskud år til dato."))
    elif result is not None and result < 0:
        quick_warnings.append(("OBS", "Virksomheden har underskud år til dato."))

    if safety_margin is not None and safety_margin > 0:
        quick_warnings.append(("OK", "Omsætningen ligger over den beregnede nulpunktsomsætning."))
    elif safety_margin is not None and safety_margin < 0:
        quick_warnings.append(("OBS", "Omsætningen ligger under den beregnede nulpunktsomsætning."))

    if equity is not None and equity < 0:
        quick_warnings.append(("OBS", "Egenkapitalen er negativ og bør forklares."))

    if revenue_change is not None and revenue_change < -0.10:
        quick_warnings.append(("OBS", "Omsætningen er faldet mere end 10% sammenlignet med sidste år."))

    if direct_cost_change is not None and direct_cost_change > 0.10:
        quick_warnings.append(("OBS", "Direkte omkostninger er steget mere end 10% sammenlignet med sidste år."))

    if not quick_warnings:
        quick_warnings.append(("OK", "Der blev ikke fundet tydelige automatiske OBS-punkter."))

    row = 24
    for status, text in quick_warnings[:5]:
        customer_sheet.cell(row=row, column=1).value = status
        customer_sheet.cell(row=row, column=2).value = text

        customer_sheet.cell(row=row, column=1).font = Font(bold=True)
        customer_sheet.cell(row=row, column=2).alignment = Alignment(wrap_text=True, vertical="top")

        _apply_status_fill(customer_sheet.cell(row=row, column=1))

        row += 1

    customer_sheet.cell(row=row + 1, column=1).value = "Bemærkning"
    _style_section(customer_sheet.cell(row=row + 1, column=1))

    customer_sheet.cell(row=row + 2, column=1).value = "Automatisk MVP-fortolkning. Tallene bør kontrolleres af bogholderen."
    customer_sheet.cell(row=row + 2, column=1).alignment = Alignment(wrap_text=True, vertical="top")

    # ------------------------------------------------------------------
    # Revenue
    # ------------------------------------------------------------------
    _write_title(
        revenue_sheet,
        "Omsætning",
        "Hvor kommer pengene fra? Omsætningen vises opdelt efter regnskabets omsætningslinjer."
    )

    revenue_sheet.append([])
    revenue_sheet.append(["Omsætningskategori", "Indeværende ÅTD", "Sidste år ÅTD", "Ændring"])

    for cell in revenue_sheet[4]:
        _style_header(cell)

    revenue_groups = mapped_data.get("revenue_groups", [])

    row = 5
    revenue_colors = []

    for index, item in enumerate(revenue_groups):
        current = _round_money(item.get("current_ytd"))
        previous = _round_money(item.get("previous_ytd"))

        color = _color_for_index(index)
        revenue_colors.append(color)

        revenue_sheet.cell(row=row, column=1).value = item.get("name")
        revenue_sheet.cell(row=row, column=2).value = current
        revenue_sheet.cell(row=row, column=3).value = previous
        revenue_sheet.cell(row=row, column=4).value = _difference(current, previous)[0]

        revenue_sheet.cell(row=row, column=1).fill = PatternFill("solid", fgColor=_light_fill_color(color))
        revenue_sheet.cell(row=row, column=2).fill = PatternFill("solid", fgColor=_light_fill_color(color))
        revenue_sheet.cell(row=row, column=1).font = Font(bold=True, color="111827")

        for col in range(2, 5):
            revenue_sheet.cell(row=row, column=col).number_format = _money_format()

        row += 1

    if revenue_groups:
        revenue_chart = BarChart()
        revenue_chart.title = "Omsætning fordelt på kategorier"
        revenue_chart.y_axis.title = "Beløb"
        revenue_chart.x_axis.title = "Kategori"

        rev_data = Reference(revenue_sheet, min_col=2, max_col=3, min_row=4, max_row=revenue_sheet.max_row)
        rev_cats = Reference(revenue_sheet, min_col=1, min_row=5, max_row=revenue_sheet.max_row)

        revenue_chart.add_data(rev_data, titles_from_data=True)
        revenue_chart.set_categories(rev_cats)
        revenue_chart.height = 9
        revenue_chart.width = 18

        _apply_chart_current_vs_reference_colors(revenue_chart, revenue_colors)

        revenue_sheet.add_chart(revenue_chart, _chart_anchor(revenue_sheet, "A"))

        revenue_pie = PieChart()
        revenue_pie.title = "Fordeling af omsætning"

        pie_data = Reference(revenue_sheet, min_col=2, min_row=5, max_row=revenue_sheet.max_row)
        pie_labels = Reference(revenue_sheet, min_col=1, min_row=5, max_row=revenue_sheet.max_row)

        revenue_pie.add_data(pie_data, titles_from_data=False)
        revenue_pie.set_categories(pie_labels)
        revenue_pie.height = 10
        revenue_pie.width = 14

        revenue_pie.series[0].data_points = []
        for index, color in enumerate(revenue_colors):
            point = DataPoint(idx=index)
            point.graphicalProperties.solidFill = color
            revenue_pie.series[0].data_points.append(point)

        # Same sheet has two charts, so pie chart goes below the first chart
        revenue_sheet.add_chart(revenue_pie, f"A{revenue_sheet.max_row + 24}")

    # ------------------------------------------------------------------
    # Development, year to date
    # ------------------------------------------------------------------
    _write_title(
        development_sheet,
        "Udvikling ÅTD",
        "År til dato sammenlignet med samme periode sidste år."
    )

    development_sheet.append([])
    development_sheet.append(["Nøgletal", "Indeværende ÅTD", "Sidste år ÅTD", "Ændring", "Ændring %", "Status"])

    for cell in development_sheet[4]:
        _style_header(cell)

    development_names = ["Omsætning", "Direkte omkostninger", "Dækningsbidrag", "Resultat efter skat"]

    row = 5
    development_colors = []

    for index, name in enumerate(development_names):
        item = _comparison_value(mapped_data, name)

        if not item:
            continue

        # Keep the sign: a loss must not look like a profit in this sheet.
        current = _round_money(item.get("current_ytd"))
        previous = _round_money(item.get("previous_ytd"))
        change, change_percent = _difference(current, previous)

        higher_is_good = name != "Direkte omkostninger"
        status = _change_text(current, previous, higher_is_good=higher_is_good)

        color = _color_for_index(index)
        development_colors.append(color)

        development_sheet.cell(row=row, column=1).value = name
        development_sheet.cell(row=row, column=2).value = current
        development_sheet.cell(row=row, column=3).value = previous
        development_sheet.cell(row=row, column=4).value = change
        development_sheet.cell(row=row, column=5).value = change_percent
        development_sheet.cell(row=row, column=6).value = status

        _apply_row_category_color(development_sheet, row, color, columns=[1, 2])
        _apply_change_fill(development_sheet.cell(row=row, column=4), status)
        _apply_change_fill(development_sheet.cell(row=row, column=5), status)
        _apply_status_fill(development_sheet.cell(row=row, column=6))

        for col in range(2, 5):
            development_sheet.cell(row=row, column=col).number_format = _money_format()

        development_sheet.cell(row=row, column=5).number_format = _percent_format()

        row += 1

    dev_chart = BarChart()
    dev_chart.title = "Udvikling ÅTD vs sidste år"
    dev_chart.y_axis.title = "Beløb"
    dev_chart.x_axis.title = "Nøgletal"

    dev_data = Reference(development_sheet, min_col=2, max_col=3, min_row=4, max_row=development_sheet.max_row)
    dev_cats = Reference(development_sheet, min_col=1, min_row=5, max_row=development_sheet.max_row)

    dev_chart.add_data(dev_data, titles_from_data=True)
    dev_chart.set_categories(dev_cats)
    dev_chart.height = 10
    dev_chart.width = 22

    _apply_chart_current_vs_reference_colors(dev_chart, development_colors)

    development_sheet.add_chart(dev_chart, _chart_anchor(development_sheet, "A"))

    # ------------------------------------------------------------------
    # Development, period
    # ------------------------------------------------------------------
    _write_title(
        period_development_sheet,
        "Udvikling periode",
        "Aktuel periode sammenlignet med samme periode sidste år."
    )

    period_development_sheet.append([])
    period_development_sheet.append(["Nøgletal", "Indeværende periode", "Samme periode sidste år", "Ændring", "Ændring %", "Status"])

    for cell in period_development_sheet[4]:
        _style_header(cell)

    period_rows = [
        (name, values["current"], values["previous"], name != "Direkte omkostninger")
        for name, values in mapped_data["period_key_figures"].items()
    ]

    row = 5
    period_colors = []

    for index, (name, current, previous, higher_is_good) in enumerate(period_rows):
        current = _round_money(current)
        previous = _round_money(previous)
        change, change_percent = _difference(current, previous)
        status = _change_text(current, previous, higher_is_good=higher_is_good)

        color = _color_for_index(index)
        period_colors.append(color)

        period_development_sheet.cell(row=row, column=1).value = name
        period_development_sheet.cell(row=row, column=2).value = current
        period_development_sheet.cell(row=row, column=3).value = previous
        period_development_sheet.cell(row=row, column=4).value = change
        period_development_sheet.cell(row=row, column=5).value = change_percent
        period_development_sheet.cell(row=row, column=6).value = status

        # Helper columns for chart only.
        # Keeps signed values so negative results are shown below the axis.
        period_development_sheet.cell(row=row, column=8).value = current
        period_development_sheet.cell(row=row, column=9).value = previous

        _apply_row_category_color(period_development_sheet, row, color, columns=[1, 2])
        _apply_change_fill(period_development_sheet.cell(row=row, column=4), status)
        _apply_change_fill(period_development_sheet.cell(row=row, column=5), status)
        _apply_status_fill(period_development_sheet.cell(row=row, column=6))

        for col in range(2, 5):
            period_development_sheet.cell(row=row, column=col).number_format = _money_format()

        period_development_sheet.cell(row=row, column=5).number_format = _percent_format()

        row += 1

    period_development_sheet["H4"] = "Indeværende periode"
    period_development_sheet["I4"] = "Samme periode sidste år"

    period_chart = BarChart()
    period_chart.title = "Aktuel periode vs samme periode sidste år"
    period_chart.y_axis.title = "Beløb"
    period_chart.x_axis.title = "Nøgletal"

    period_data = Reference(period_development_sheet, min_col=8, max_col=9, min_row=4, max_row=period_development_sheet.max_row)
    period_cats = Reference(period_development_sheet, min_col=1, min_row=5, max_row=period_development_sheet.max_row)

    period_chart.add_data(period_data, titles_from_data=True)
    period_chart.set_categories(period_cats)
    period_chart.height = 10
    period_chart.width = 22

    _apply_chart_current_vs_reference_colors(period_chart, period_colors)

    period_development_sheet.add_chart(period_chart, _chart_anchor(period_development_sheet, "A"))

    # ------------------------------------------------------------------
    # Break-even revenue
    # ------------------------------------------------------------------
    _write_title(
        break_even_sheet,
        "Nulpunktsomsætning",
        "Hvor meget skal virksomheden cirka omsætte for at gå i nul?"
    )

    break_even_sheet.append([])
    break_even_sheet.append(["Post", "Beløb", "Forklaring"])

    for cell in break_even_sheet[4]:
        _style_header(cell)

    break_even_rows = [
        ("Faktisk omsætning", revenue, "Den faktiske omsætning år til dato.", "2563EB"),
        ("Nulpunktsomsætning", break_even, "Ca. omsætning der kræves for at resultatet går i nul.", "F97316"),
        ("Sikkerhedsmargin", safety_margin, "Hvor meget omsætningen ligger over/under nulpunktet.", "16A34A" if safety_margin and safety_margin > 0 else "DC2626"),
    ]

    row = 5
    break_even_colors = []

    for name, amount, explanation, color in break_even_rows:
        break_even_colors.append(color)

        break_even_sheet.cell(row=row, column=1).value = name
        break_even_sheet.cell(row=row, column=2).value = amount
        break_even_sheet.cell(row=row, column=3).value = explanation

        _write_color_cell(break_even_sheet, row, 1, color, name)
        break_even_sheet.cell(row=row, column=2).fill = PatternFill("solid", fgColor=_light_fill_color(color))
        break_even_sheet.cell(row=row, column=2).font = Font(bold=True, color="111827")
        break_even_sheet.cell(row=row, column=2).number_format = _money_format()
        break_even_sheet.cell(row=row, column=3).fill = PatternFill("solid", fgColor=_light_fill_color(color))
        break_even_sheet.cell(row=row, column=3).alignment = Alignment(wrap_text=True, vertical="top")

        row += 1

    break_even_sheet["A10"] = "Dækningsgrad"
    break_even_sheet["B10"] = contribution_margin
    break_even_sheet["C10"] = "Dækningsgrad bruges til at beregne nulpunktsomsætningen."
    break_even_sheet["B10"].number_format = _percent_format()
    break_even_sheet["C10"].alignment = Alignment(wrap_text=True, vertical="top")

    break_even_chart = BarChart()
    break_even_chart.title = "Faktisk omsætning vs nulpunktsomsætning"
    break_even_chart.y_axis.title = "Beløb"
    break_even_chart.x_axis.title = "Post"

    be_data = Reference(break_even_sheet, min_col=2, min_row=4, max_row=7)
    be_cats = Reference(break_even_sheet, min_col=1, min_row=5, max_row=7)

    break_even_chart.add_data(be_data, titles_from_data=True)
    break_even_chart.set_categories(be_cats)
    break_even_chart.height = 10
    break_even_chart.width = 20

    _apply_chart_point_colors(break_even_chart, break_even_colors, use_light_for_second_series=False)

    break_even_sheet.add_chart(break_even_chart, "A17")

    break_even_sheet["A13"] = "Bemærkning"
    _style_section(break_even_sheet["A13"])
    break_even_sheet["A14"] = "Nulpunktsomsætning er en forenklet beregning. Den bør kontrolleres af bogholderen, især fordi faste og variable omkostninger kan variere fra virksomhed til virksomhed."
    break_even_sheet["A14"].alignment = Alignment(wrap_text=True, vertical="top")

    # ------------------------------------------------------------------
    # Costs
    # ------------------------------------------------------------------
    _write_title(
        expenses_sheet,
        "Omkostninger",
        "Hvad koster mest? Omkostninger vises som grupper fra regnskabets sektioner."
    )

    expenses_sheet.append([])
    expenses_sheet.append(["Omkostningsgruppe", "Indeværende ÅTD", "Sidste år ÅTD", "Ændring", "Status"])

    for cell in expenses_sheet[4]:
        _style_header(cell)

    sorted_expenses = sorted(
        mapped_data.get("expense_groups", []),
        key=lambda item: item.get("current_ytd") or 0,
        reverse=True
    )

    row = 5
    expense_colors = []

    for index, item in enumerate(sorted_expenses):
        current = _round_money(item.get("current_ytd"))
        previous = _round_money(item.get("previous_ytd"))
        change = _difference(current, previous)[0]
        status = _change_text(current, previous, higher_is_good=False)

        color = _color_for_index(index)
        expense_colors.append(color)

        expenses_sheet.cell(row=row, column=1).value = item["name"]
        expenses_sheet.cell(row=row, column=2).value = current
        expenses_sheet.cell(row=row, column=3).value = previous
        expenses_sheet.cell(row=row, column=4).value = change
        expenses_sheet.cell(row=row, column=5).value = status

        _apply_row_category_color(expenses_sheet, row, color, columns=[1, 2])
        _apply_change_fill(expenses_sheet.cell(row=row, column=4), status)
        _apply_status_fill(expenses_sheet.cell(row=row, column=5))

        for col in range(2, 5):
            expenses_sheet.cell(row=row, column=col).number_format = _money_format()

        row += 1

    expenses_chart = BarChart()
    expenses_chart.type = "bar"
    expenses_chart.title = "Omkostninger sorteret efter størrelse"
    expenses_chart.y_axis.title = "Omkostningsgruppe"
    expenses_chart.x_axis.title = "Beløb"

    exp_data = Reference(expenses_sheet, min_col=2, min_row=4, max_row=expenses_sheet.max_row)
    exp_cats = Reference(expenses_sheet, min_col=1, min_row=5, max_row=expenses_sheet.max_row)

    expenses_chart.add_data(exp_data, titles_from_data=True)
    expenses_chart.set_categories(exp_cats)
    expenses_chart.height = 12
    expenses_chart.width = 24

    _apply_chart_point_colors(expenses_chart, expense_colors, use_light_for_second_series=False)

    expenses_sheet.add_chart(expenses_chart, _chart_anchor(expenses_sheet, "A"))

    # ------------------------------------------------------------------
    # Balance sheet
    # ------------------------------------------------------------------
    _write_title(
        balance_sheet,
        "Balance",
        "Kort sundhedstjek: aktiver, gæld og egenkapital."
    )

    balance_sheet.append([])
    balance_sheet.append(["Post", "Beløb", "Forklaring"])

    for cell in balance_sheet[4]:
        _style_header(cell)

    balance_rows = [
        ("Aktiver", assets, "Det virksomheden ejer/har til gode.", "2563EB"),
        ("Gæld", debt, "Det virksomheden skylder.", "DC2626"),
        ("Egenkapital", equity, "Ejernes værdi i virksomheden. Negativ værdi bør undersøges.", "9333EA"),
        ("Passiver", liabilities, "Gæld + egenkapital. Skal balancere med aktiver.", "4B5563"),
    ]

    row = 5
    balance_colors = []

    for name, amount, explanation, color in balance_rows:
        balance_colors.append(color)

        balance_sheet.cell(row=row, column=1).value = name
        balance_sheet.cell(row=row, column=2).value = amount
        balance_sheet.cell(row=row, column=3).value = explanation
        balance_sheet.cell(row=row, column=4).value = amount

        _write_color_cell(balance_sheet, row, 1, color, name)
        balance_sheet.cell(row=row, column=2).fill = PatternFill("solid", fgColor=_light_fill_color(color))
        balance_sheet.cell(row=row, column=2).font = Font(bold=True, color="111827")
        balance_sheet.cell(row=row, column=2).number_format = _money_format()
        balance_sheet.cell(row=row, column=3).fill = PatternFill("solid", fgColor=_light_fill_color(color))
        balance_sheet.cell(row=row, column=3).alignment = Alignment(wrap_text=True, vertical="top")

        row += 1

    balance_chart = BarChart()
    balance_chart.title = "Aktiver, gæld og egenkapital"
    balance_chart.y_axis.title = "Beløb"
    balance_chart.x_axis.title = "Post"

    bal_data = Reference(balance_sheet, min_col=4, min_row=5, max_row=8)
    bal_cats = Reference(balance_sheet, min_col=1, min_row=5, max_row=8)

    balance_chart.add_data(bal_data, titles_from_data=False)
    balance_chart.set_categories(bal_cats)
    balance_chart.height = 10
    balance_chart.width = 18

    _apply_chart_point_colors(balance_chart, balance_colors, use_light_for_second_series=False)

    balance_sheet.add_chart(balance_chart, _chart_anchor(balance_sheet, "A"))

    # ------------------------------------------------------------------
    # Points to look at
    # ------------------------------------------------------------------
    _write_title(
        warnings_sheet,
        "OBS-punkter",
        "Automatisk liste over ting ejeren eller bogholderen bør kigge på."
    )

    warnings_sheet.append([])
    warnings_sheet.append(["Status", "Område", "Forklaring", "Forslag til spørgsmål"])

    for cell in warnings_sheet[4]:
        _style_header(cell)

    warning_rows = []

    revenue_change = _get_change_percent(mapped_data, "Omsætning")
    direct_cost_change = _get_change_percent(mapped_data, "Direkte omkostninger")

    if result is not None and result > 0:
        warning_rows.append(["OK", "Resultat", "Virksomheden har overskud i perioden år til dato.", "Er resultatet som forventet?"])
    elif result is not None and result < 0:
        warning_rows.append(["OBS", "Resultat", "Virksomheden har underskud år til dato.", "Hvilke omkostninger eller fald i omsætning forklarer underskuddet?"])

    if equity is not None and equity < 0:
        warning_rows.append(["OBS", "Egenkapital", "Egenkapitalen er negativ.", "Skyldes det tidligere underskud, privat hævning, mellemregning eller noget andet?"])
    elif equity is not None and equity > 0:
        warning_rows.append(["OK", "Egenkapital", "Egenkapitalen er positiv.", "Er niveauet tilfredsstillende for virksomheden?"])

    if safety_margin is not None and safety_margin > 0:
        warning_rows.append(["OK", "Nulpunktsomsætning", "Omsætningen ligger over den beregnede nulpunktsomsætning.", "Hvor stor sikkerhedsmargin ønsker ejeren?"])
    elif safety_margin is not None and safety_margin < 0:
        warning_rows.append(["OBS", "Nulpunktsomsætning", "Omsætningen ligger under den beregnede nulpunktsomsætning.", "Hvor meget skal omsætningen øges eller omkostningerne sænkes?"])

    if revenue_change is not None and revenue_change < -0.10:
        warning_rows.append(["OBS", "Omsætning", "Omsætningen er faldet mere end 10% sammenlignet med sidste år.", "Er faldet forventet, sæsonbestemt eller et problem?"])
    elif revenue_change is not None and revenue_change > 0.10:
        warning_rows.append(["OK", "Omsætning", "Omsætningen er steget mere end 10% sammenlignet med sidste år.", "Skyldes stigningen flere kunder, højere priser eller større opgaver?"])

    if direct_cost_change is not None and direct_cost_change > 0.10:
        warning_rows.append(["OBS", "Direkte omkostninger", "Direkte omkostninger er steget mere end 10% sammenlignet med sidste år.", "Er materialer, fremmed arbejde eller vareforbrug steget?"])

    if debt is not None and revenue and debt > revenue * 0.5:
        warning_rows.append(["OBS", "Gæld", "Gælden er høj i forhold til omsætningen.", "Er gælden normal for virksomheden, eller bør den forklares?"])

    if not warning_rows:
        warning_rows.append(["OK", "Samlet vurdering", "Der blev ikke fundet tydelige automatiske OBS-punkter.", "Bogholderen bør stadig kontrollere tallene."])

    row = 5
    for status, area, explanation, question in warning_rows:
        warnings_sheet.cell(row=row, column=1).value = status
        warnings_sheet.cell(row=row, column=2).value = area
        warnings_sheet.cell(row=row, column=3).value = explanation
        warnings_sheet.cell(row=row, column=4).value = question

        warnings_sheet.cell(row=row, column=1).font = Font(bold=True)
        warnings_sheet.cell(row=row, column=2).font = Font(bold=True)

        warnings_sheet.cell(row=row, column=3).alignment = Alignment(wrap_text=True, vertical="top")
        warnings_sheet.cell(row=row, column=4).alignment = Alignment(wrap_text=True, vertical="top")

        status_lower = str(status).lower()

        if status_lower == "ok":
            row_fill = POSITIVE_COLOR
        elif status_lower == "obs":
            row_fill = NEGATIVE_COLOR
        else:
            row_fill = NEUTRAL_COLOR

        for col in range(1, 5):
            warnings_sheet.cell(row=row, column=col).fill = PatternFill("solid", fgColor=row_fill)

        row += 1

    # ------------------------------------------------------------------
    # Total rows
    # ------------------------------------------------------------------
    totals_sheet.append(["Række", "Sektion", "Navn", "Periode", "Periode sidste år", "ÅTD", "ÅTD sidste år"])

    for cell in totals_sheet[1]:
        _style_header(cell)

    for item in parsed_data["totals"]:
        totals_sheet.append([
            item.get("row"),
            item.get("section"),
            item.get("name"),
            _round_money(item.get("current_period")),
            _round_money(item.get("previous_period")),
            _round_money(item.get("current_ytd")),
            _round_money(item.get("previous_ytd"))
        ])

    _format_money_columns(totals_sheet, 2, 4, 7)

    # ------------------------------------------------------------------
    # Account rows
    # ------------------------------------------------------------------
    accounts_sheet.append(["Række", "Sektion", "Kontonr", "Navn", "Periode", "Periode sidste år", "ÅTD", "ÅTD sidste år"])

    for cell in accounts_sheet[1]:
        _style_header(cell)

    for account in parsed_data["accounts"]:
        accounts_sheet.append([
            account.get("row"),
            account.get("section"),
            account.get("account_no"),
            account.get("name"),
            _round_money(account.get("current_period")),
            _round_money(account.get("previous_period")),
            _round_money(account.get("current_ytd")),
            _round_money(account.get("previous_ytd"))
        ])

    _format_money_columns(accounts_sheet, 2, 5, 8)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    for sheet in [
        customer_sheet,
        revenue_sheet,
        development_sheet,
        period_development_sheet,
        break_even_sheet,
        expenses_sheet,
        balance_sheet,
        warnings_sheet,
        totals_sheet,
        accounts_sheet
    ]:
        _apply_base_style(sheet)
        sheet.freeze_panes = "A4"
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 1

    customer_sheet.column_dimensions["A"].width = 28
    customer_sheet.column_dimensions["B"].width = 70
    customer_sheet.column_dimensions["C"].width = 90

    revenue_sheet.column_dimensions["A"].width = 42
    revenue_sheet.column_dimensions["B"].width = 22
    revenue_sheet.column_dimensions["C"].width = 22
    revenue_sheet.column_dimensions["D"].width = 22

    development_sheet.column_dimensions["A"].width = 28
    development_sheet.column_dimensions["B"].width = 22
    development_sheet.column_dimensions["C"].width = 22
    development_sheet.column_dimensions["D"].width = 22
    development_sheet.column_dimensions["E"].width = 14
    development_sheet.column_dimensions["F"].width = 18

    period_development_sheet.column_dimensions["A"].width = 28
    period_development_sheet.column_dimensions["B"].width = 22
    period_development_sheet.column_dimensions["C"].width = 26
    period_development_sheet.column_dimensions["D"].width = 22
    period_development_sheet.column_dimensions["E"].width = 14
    period_development_sheet.column_dimensions["F"].width = 18
    period_development_sheet.column_dimensions["H"].width = 2
    period_development_sheet.column_dimensions["I"].width = 2

    for helper_col in ["H", "I"]:
        for helper_cell in period_development_sheet[helper_col]:
            helper_cell.font = Font(color="FFFFFF")

    break_even_sheet.column_dimensions["A"].width = 28
    break_even_sheet.column_dimensions["B"].width = 24
    break_even_sheet.column_dimensions["C"].width = 90

    expenses_sheet.column_dimensions["A"].width = 34
    expenses_sheet.column_dimensions["B"].width = 22
    expenses_sheet.column_dimensions["C"].width = 22
    expenses_sheet.column_dimensions["D"].width = 22
    expenses_sheet.column_dimensions["E"].width = 18

    balance_sheet.column_dimensions["A"].width = 24
    balance_sheet.column_dimensions["B"].width = 22
    balance_sheet.column_dimensions["C"].width = 70
    balance_sheet.column_dimensions["D"].width = 2

    for helper_cell in balance_sheet["D"]:
        helper_cell.font = Font(color="FFFFFF")

    warnings_sheet.column_dimensions["A"].width = 14
    warnings_sheet.column_dimensions["B"].width = 24
    warnings_sheet.column_dimensions["C"].width = 70
    warnings_sheet.column_dimensions["D"].width = 70

    totals_sheet.column_dimensions["A"].width = 10
    totals_sheet.column_dimensions["B"].width = 28
    totals_sheet.column_dimensions["C"].width = 42
    totals_sheet.column_dimensions["D"].width = 22
    totals_sheet.column_dimensions["E"].width = 22
    totals_sheet.column_dimensions["F"].width = 22
    totals_sheet.column_dimensions["G"].width = 22

    accounts_sheet.column_dimensions["A"].width = 10
    accounts_sheet.column_dimensions["B"].width = 28
    accounts_sheet.column_dimensions["C"].width = 12
    accounts_sheet.column_dimensions["D"].width = 46
    accounts_sheet.column_dimensions["E"].width = 22
    accounts_sheet.column_dimensions["F"].width = 22
    accounts_sheet.column_dimensions["G"].width = 22
    accounts_sheet.column_dimensions["H"].width = 22

    # Labels come from the input file, and openpyxl turns text starting with "="
    # into a live formula. This workbook has no formulas of its own: keep it text.
    for sheet in wb:
        for row_cells in sheet.iter_rows():
            for cell in row_cells:
                if cell.data_type == "f":
                    cell.data_type = "s"

    wb.save(output_file)
    return output_file
