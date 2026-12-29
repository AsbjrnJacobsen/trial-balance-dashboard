"""Writes made-up trial balance exports (.xlsx) for the tests and the demo.

Everything here is invented: the business is an imaginary bike shop, and every
account and amount was made up for this repository. Only the file *layout*
follows a real kind of export: title row, two header rows, section headings,
"... i alt" (total) rows, non-breaking spaces in empty cells, and credit-negative
signs (revenue, debt and equity are negative).

Total rows are summed here from the account rows. The expected figures in the
tests are NOT taken from this module - they are worked out separately, step by
step, in tests/expected.py.
"""

from pathlib import Path

from openpyxl import Workbook

NBSP = "\xa0"

PERIOD = "01.04.26 - 30.06.26"
PERIOD_PREVIOUS = "01.04.25 - 30.06.25"
YTD = "01.01.26 - 30.06.26"
YTD_PREVIOUS = "01.01.25 - 30.06.25"

# Account rows: number, name, period, period last year, year to date, YTD last year.
REVENUE = [
    (1100, "Salg af cykler", -300000, -480000, -620000, -850000),
    (1200, "Værkstedsreparationer", -130000, -110000, -240000.75, -200000),
    (1300, "Udlejning af ladcykler", -30000, 0, -40000, 0),
]
DIRECT_COSTS = [
    (1510, "Indkøb af cykler", 200000, 240000, 380000, 430000),
    (1520, "Reservedele", 60000, 50000, 130000.45, 95000),
    (1530, "Fragt på varekøb", 16000, 12000, 30000, 25000),
]
WAGES = [
    (2110, "Løn, butik og værksted", 105000, 90000, 210000, 180000),
    (2120, "Pension", 10500, 9000, 21000, 18000),
    # A credit inside a cost group: must reduce the group, not add to it.
    (2130, "Lønrefusion", -5500, 0, -11000, 0),
]
SALES_COSTS = [
    (2410, "Annoncer", 7000, 10000, 14500.20, 20000),
    (2420, "Messer og cykelløb", 3000, 6000, 5500, 12000),
]
PREMISES = [
    (2610, "Butikshusleje", 48000, 45000, 96000, 90000),
    (2620, "Strøm og varme", 7000, 5000, 18250, 12000),
    (2630, "Rengøring", 3000, 3000, 5750, 6000),
]
ADMINISTRATION = [
    (2810, "Kassesystem", 6200, 5000, 12400, 10000),
    (2820, "Regnskabshjælp", 0, 0, 20000, 18000),
    (2830, "Erhvervsforsikring", 4800, 4500, 9600, 9000),
    (2840, "Internet", 1500, 1500, 3000, 3000),
]
DEPRECIATION = [
    (3110, "Afskrivning, værkstedsudstyr", 6000, 6000, 12000, 12000),
]
INTEREST_INCOME = [
    (3310, "Renter af indestående", -400, -200, -764, -500),
]
INTEREST_COSTS = [
    (3410, "Renter, kassekredit", 2300, 1500, 4500, 3000),
    (3420, "Renter, leverandører", 100, 200, 499, 500),
]
EQUIPMENT = [
    (4110, "Værkstedsudstyr, kostpris primo", 0, 0, 160000, 160000),
    (4120, "Værkstedsudstyr, køb i året", 25000, 0, 25000, 0),
    (4130, "Værkstedsudstyr, afskrevet primo", 0, 0, -60000, -36000),
    (4140, "Værkstedsudstyr, afskrevet i året", -6000, -6000, -12000, -12000),
]
CURRENT_ASSETS = [
    (4310, "Lager af cykler og dele", 10000, -15000, 180000, 150000),
    (4320, "Debitorer", -8000, 12000, 42500.10, 60000),
    (4330, "Driftskonto", -41000, 70000, 14499.90, 98000),
]
EQUITY = [
    (5110, "Overført resultat primo", 0, 0, -130000, -23000),
    (5120, "Indskudt kapital", 0, 0, -40000, -40000),
]
DEBT = [
    (5310, "Kreditorer", 3500, 20000, -118734.90, -110000),
    (5320, "Kassekredit", 5000, 10000, -50000, -60000),
]
VAT = [
    (5410, "Moms af salg", -57500, -73000, -112500, -130000),
    (5420, "Moms af køb", 50500, 78000, 75000, 90000),
]
OTHER_DEBT = [
    (5510, "A-skat, ikke afregnet", 3000, 4000, -20000, -25000),
    (5520, "Feriepenge, ikke afregnet", 1000, 1500, -15000, -15000),
]

ACCOUNT_GROUPS = (
    REVENUE, DIRECT_COSTS, WAGES, SALES_COSTS, PREMISES, ADMINISTRATION, DEPRECIATION,
    INTEREST_INCOME, INTEREST_COSTS, EQUIPMENT, CURRENT_ASSETS, EQUITY, DEBT, VAT, OTHER_DEBT,
)


def _sum(*groups):
    return [round(sum(row[column] for group in groups for row in group), 2) for column in range(2, 6)]


def _new_sheet():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append([None])
    sheet.append(["DEMO"])
    sheet.append(["Rapporter > Regnskab >"])
    sheet.append([f"Saldobalance for perioden {PERIOD}"])
    sheet.append([None, None, "Perioden", None, "År til dato", None])
    # The export glues the label and the dates together without a space.
    sheet.append([
        "Nr.", "Navn",
        f"Indeværende år{PERIOD}", f"Året før{PERIOD_PREVIOUS}",
        f"Indeværende år{YTD}", f"Året før{YTD_PREVIOUS}",
        "Note",
    ])
    for merged in ("A3:G3", "A4:G4", "A5:B5", "C5:D5", "E5:F5"):
        sheet.merge_cells(merged)
    return workbook, sheet


def _save(workbook, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path


def write_grouped(path):
    """Grouped export with sections and total rows (the supported format)."""
    workbook, sheet = _new_sheet()

    def heading(text):
        sheet.append([NBSP, text, NBSP, None, NBSP, None])

    def total(name, *groups):
        sheet.append([NBSP, name, *_sum(*groups)])

    def section(title, rows, total_name=None):
        heading(title)
        for row in rows:
            sheet.append(list(row))
        total(total_name or f"{title} i alt", rows)

    def blank():
        heading(None)

    running = [REVENUE, DIRECT_COSTS]

    heading("RESULTATOPGØRELSE")
    blank()
    section("Omsætning", REVENUE)
    blank()
    section("Direkte omkostninger", DIRECT_COSTS)
    total("Dækningsbidrag", *running)
    blank()
    section("Lønninger", WAGES)
    blank()
    heading("Kapacitetsomkostninger")  # heading without accounts or a total
    blank()
    section("Salgsomkostninger", SALES_COSTS)
    blank()
    section("Lokaleomkostninger", PREMISES)
    blank()
    section("Administrationsomkostninger", ADMINISTRATION)
    running += [WAGES, SALES_COSTS, PREMISES, ADMINISTRATION]
    total("Resultat før afskrivninger", *running)
    blank()
    section("Afskrivninger", DEPRECIATION)
    running += [DEPRECIATION]
    total("Resultat før renter", *running)
    blank()
    section("Renteindtægter", INTEREST_INCOME)
    blank()
    section("Renteudgifter", INTEREST_COSTS)
    running += [INTEREST_INCOME, INTEREST_COSTS]
    total("Resultat før ekstraordinære poster", *running)
    blank()
    heading("Ekstraordinære poster")
    total("Resultat før skat", *running)
    blank()
    heading("Selskabsskat")
    total("RESULTAT EFTER SKAT", *running)
    blank()

    heading("AKTIVER")
    blank()
    heading("Anlægsaktiver")
    blank()
    section("Værkstedsudstyr", EQUIPMENT)
    blank()
    total("Anlægsaktiver i alt", EQUIPMENT)
    blank()
    section("Omsætningsaktiver", CURRENT_ASSETS)
    total("AKTIVER I ALT", EQUIPMENT, CURRENT_ASSETS)
    blank()

    heading("PASSIVER")
    blank()
    heading("EGENKAPITAL")
    for row in EQUITY:
        sheet.append(list(row))
    total("Periodens resultat efter skat", *running)
    total("EGENKAPITAL I ALT", *running, EQUITY)
    blank()
    heading("HENSÆTTELSER")
    blank()
    heading("GÆLD")
    for row in DEBT:
        sheet.append(list(row))
    blank()
    section("Moms og afgifter", VAT)
    blank()
    # "Anden gæld i alt" contains "gæld i alt" and comes first in the file,
    # so a careless name lookup would report it as the total debt.
    section("Anden gæld", OTHER_DEBT)
    total("GÆLD I ALT", DEBT, VAT, OTHER_DEBT)
    total("PASSIVER I ALT", *running, EQUITY, DEBT, VAT, OTHER_DEBT)
    total("Nulkontrol", *ACCOUNT_GROUPS)

    return _save(workbook, path)


def write_flat(path):
    """The same accounts as a plain list without sections or total rows."""
    workbook, sheet = _new_sheet()

    for group in ACCOUNT_GROUPS:
        for row in group:
            sheet.append(list(row))

    return _save(workbook, path)
