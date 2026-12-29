"""Prints an HTML dashboard to PDF with an installed Edge, Chrome or Chromium.

    python tools/export_pdf.py [path/to/dashboard.html]
"""

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright


def export_html_to_pdf(
    html_path="output/dashboards/regnskab_dashboard.html",
    pdf_path="output/dashboards/regnskab_dashboard.pdf",
):
    html_file = Path(html_path).resolve()
    pdf_file = Path(pdf_path).resolve()
    pdf_file.parent.mkdir(parents=True, exist_ok=True)

    if not html_file.exists():
        raise FileNotFoundError(f"HTML dashboard not found: {html_file}")

    html_url = html_file.as_uri()

    with sync_playwright() as p:
        browser = None

        # Prefer installed Edge. Fallback to Chrome channel.
        launch_errors = []

        for channel in ["msedge", "chrome"]:
            try:
                browser = p.chromium.launch(channel=channel, headless=True)
                break
            except Exception as exc:
                launch_errors.append(f"{channel}: {exc}")

        if browser is None:
            # Fallback to bundled Chromium if installed through `playwright install chromium`.
            try:
                browser = p.chromium.launch(headless=True)
            except Exception as exc:
                launch_errors.append(f"bundled chromium: {exc}")
                joined_errors = "\n".join(launch_errors)
                raise RuntimeError(
                    "Could not launch any Playwright Chromium browser.\n"
                    "Try running: python -m playwright install chromium\n\n"
                    f"{joined_errors}"
                )

        page = browser.new_page(viewport={"width": 1200, "height": 1600})
        page.goto(html_url, wait_until="networkidle")

        page.pdf(
            path=str(pdf_file),
            format="A4",
            print_background=True,
            display_header_footer=False,
            margin={
                "top": "10mm",
                "right": "10mm",
                "bottom": "10mm",
                "left": "10mm",
            },
            prefer_css_page_size=True,
        )

        browser.close()

    if not pdf_file.exists():
        raise RuntimeError(f"PDF was not created: {pdf_file}")

    if pdf_file.stat().st_size < 10_000:
        raise RuntimeError(f"PDF looks too small: {pdf_file.stat().st_size} bytes")

    return pdf_file


if __name__ == "__main__":
    if len(sys.argv) > 1:
        output = export_html_to_pdf(sys.argv[1], Path(sys.argv[1]).with_suffix(".pdf"))
    else:
        output = export_html_to_pdf()
    print(f"PDF dashboard: {output}")
