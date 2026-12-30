"""Total-row lookup shared by the normaliser, the validator and the mapper."""

# Accepted names, so the figures and the checks always use the same rows.
REVENUE_TOTAL_NAMES = ("omsætning i alt", "nettoomsætning i alt", "indtægter i alt")
DIRECT_COST_TOTAL_NAMES = ("direkte omkostninger i alt", "vareforbrug i alt")
AFTER_TAX_RESULT_NAMES = ("resultat efter skat", "periodens resultat efter skat")


def normalize_name(text):
    return " ".join(str(text or "").lower().split())


def find_result(totals):
    """The result after tax in the income statement. The equity has a row with the same name.

    A heading can be missing, so a row can be in the block above its own. But the assets always come
    between the two. Without any row from there, nothing tells the two results apart."""
    assets = [
        item["row"] for item in totals
        if item.get("block") == "aktiver" or normalize_name(item["name"]) == "aktiver i alt"
    ]
    if not assets:
        return None

    return find_total([item for item in totals if item["row"] < min(assets)], *AFTER_TAX_RESULT_NAMES)


def find_total(totals, *search_texts):
    """Find a total row by its full name.

    A partial match is never used: "Anden gæld i alt" contains "gæld i alt", so
    it would stand in for the total debt when that row has no amounts."""
    for search_text in search_texts:
        needle = normalize_name(search_text)

        for item in totals:
            if normalize_name(item["name"]) == needle:
                return item

    return None
