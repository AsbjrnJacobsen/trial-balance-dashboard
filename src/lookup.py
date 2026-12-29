"""Total-row lookup shared by the normaliser, the validator and the mapper."""

# Accepted names, so the figures and the checks always use the same rows.
REVENUE_TOTAL_NAMES = ("omsætning i alt", "nettoomsætning i alt", "indtægter i alt")
DIRECT_COST_TOTAL_NAMES = ("direkte omkostninger i alt", "vareforbrug i alt")
AFTER_TAX_RESULT_NAMES = ("resultat efter skat", "periodens resultat efter skat")


def normalize_name(text):
    return str(text or "").lower().replace("\xa0", " ").strip()


def find_total(totals, *search_texts):
    """Find a total row by name. An exact match wins over a partial match."""
    for search_text in search_texts:
        needle = normalize_name(search_text)

        for item in totals:
            if normalize_name(item["name"]) == needle:
                return item

        for item in totals:
            if needle in normalize_name(item["name"]):
                return item

    return None
