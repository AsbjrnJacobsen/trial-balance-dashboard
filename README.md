# Trial balance dashboard

A command line tool that turns a Danish trial balance (*saldobalance*) from a
bookkeeping program into an HTML page a business owner can read.

It is a helper for talking about the numbers. It is **not accounting advice**
and not a financial statement. A bookkeeper should check the figures before
anyone acts on them.

![The top of the page, made from invented figures](docs/demo.png)

## Problem

A trial balance is a long list of accounts and amounts. It is hard to read if
you are not a bookkeeper, and the signs are easy to get wrong: exports usually
show revenue, debt and equity as negative numbers. Read as it stands, a loss
looks like a profit.

## Solution

The tool reads a grouped export (`.xlsx`), turns the signs, checks the totals
in the file against each other, and writes a page with key figures, charts and
short explanations. If a check fails or cannot be run, the page says which one,
and the program ends with exit code 2. An amount that is missing in the file is
shown as "-", not as 0. When a check fails, both reports show the figures
without calling them good or bad, or better or worse than last year. A flat account list without total rows is rejected,
because it cannot be interpreted safely.

The interface, the error messages and the account names are in Danish, because
the users are Danish. Code comments and this README are in English.

```mermaid
flowchart LR
    A[Trial balance .xlsx] --> B[excel_parser<br>rows, sections, columns]
    B --> C[normalizer<br>turns the signs]
    C --> D[validator<br>4 control checks]
    C --> E[financial_mapper<br>key figures]
    D --> F[report_model]
    E --> F
    F --> G[HTML dashboard]
    E --> H[Excel control output]
    F --> H
```

- Columns are found from the header rows, not from fixed positions. A file
  without a recognised header row or without year-to-date columns is rejected,
  and so is one with two sets of them. A column whose heading has other words,
  such as "budget", is ignored.
- An amount stored as text must be in Danish format (1.234,50 or 1 234,50). An
  empty cell or a dash is a missing amount. Any other text stops the program
  with the row and column.
- A row with amounts and an unreadable account number, or a number without a
  name, also stops it. One without a number can be a subtotal with an unknown
  name. It is left out with a message.
- The signs are read from the revenue and liabilities totals. If they are
  missing or disagree, the file is rejected. So is one where it cannot be seen
  where the assets start and end.
- Cost groups come from the file's own "... i alt" (total) rows. There is no
  hard-coded chart of accounts. A total that adds up the groups right above it
  is left out, so their costs are not shown twice.
- The checks are: the zero check saved in the file is 0, assets = debt + equity
  (and the liabilities total, if the file has that row), gross profit =
  revenue - direct costs, and result = sum of all result accounts. Only the
  last one adds up accounts. The others compare totals the export has saved.

## How to run

Python 3.11 or newer. The demo needs no accounts, keys or data of your own:

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python demo.py
```

The demo writes a trial balance for an **invented** bike shop, runs the whole
pipeline and saves the result in `output/demo/dashboards/`. Open
`regnskab_dashboard.html`. The shop has revenue of 900,001 kr. and a loss of
61,235 kr., and needs about 1,053,088 kr. in revenue to break even.

With your own export:

```bash
python src/main.py path/to/export.xlsx --output-dir output
```

Optional PDF (uses an installed Edge or Chrome):

```bash
python tools/export_pdf.py output/demo/dashboards/regnskab_dashboard.html
```

**The output holds your accounts.** The HTML page and the PDF show the key
figures, and the Excel file lists every account. Spreadsheets, `data/`,
`output/` and the names of the output files are in `.gitignore`. `--save-parsed`
also saves the rows it has read, with accounts, amounts and notes, to
`parsed_data.json` for debugging. It is off by default.

## How it is tested

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest tests -q
```

Last run: 139 passed (Python 3.12 on Windows, 3.11 and 3.13 on Linux).

- No spreadsheet is stored in the repository. The tests generate their files in
  a temporary folder from made-up amounts in `tools/sample_trial_balance.py`.
- The expected figures are worked out separately from the code. Every step is
  written out in `tests/expected.py`, so you can check the arithmetic.
- The tests also cover corrupt files, an empty sheet, a missing file, a flat
  list, and totals that do not add up.
- One test blanks each total in turn, after the file has been read, and checks
  that every other figure is either unchanged or shown as missing.

GitHub Actions runs the tests and the demo on Python 3.11-3.13 for every change.

## Known limitations

- The parser is built around one export layout. Exports with other column
  headings or total names have not been tested.
- Total rows must contain saved values. If they are formulas that were never
  calculated, the file is rejected as having no totals.
- Exports that show both revenue and costs as positive numbers are not
  supported. The result will be wrong, and **the checks may still pass**,
  because they test that the totals add up, not what the signs mean.
- A business without a direct cost total always gets the "partly checked"
  warning, because the gross profit check cannot be run. Gross profit and
  break-even are left empty, unless the file has its own gross profit row.
- If the file only has a result before tax, the result after tax and break-even
  are left empty.
- The control checks only cover the current year-to-date column, not last year
  or the single period.
- A wrong amount on a balance sheet account is not found if the saved totals
  still agree with each other.
- Break-even is an estimate. It treats every cost after gross profit as fixed.
- The PDF shows the amounts next to the bars, but not the axis labels.

## How it was made

AI coding agents wrote most of the code. I set the requirements, chose between
solutions, tested and approved.

## License

MIT, see [LICENSE](LICENSE).
