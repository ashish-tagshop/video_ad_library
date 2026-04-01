"""
SearchAPI - TikTok Ads Library & Meta Ad Library Fetcher
=========================================================
Uses https://www.searchapi.io/ to query both ad libraries.

Requirements:
    pip install requests

Usage:
    Set your API key below, then run:
        python searchapi_ads_fetcher.py
"""

import os
import requests
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

# ── Configuration ────────────────────────────────────────────────────────────
API_KEY    = os.environ.get("SEARCHAPI_KEY", "")
BASE_URL   = "https://www.searchapi.io/api/v1/search"
QUERY      = "nike"                  # Change to your search keyword

# ── Helpers ──────────────────────────────────────────────────────────────────
def _get(params: dict) -> dict:
    """Make a GET request to SearchAPI and return parsed JSON."""
    params["api_key"] = API_KEY
    response = requests.get(BASE_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def pretty(data: dict) -> None:
    print(json.dumps(data, indent=2, default=str))


# ── TikTok Ads Library ───────────────────────────────────────────────────────
def fetch_tiktok_ads(
    query: str,
    country: str = "all",
    page: int = 1,
    days_back: int = 365,
) -> dict:
    """
    Fetch ads from the TikTok Ads Library.

    Parameters
    ----------
    query     : Keyword or advertiser name to search.
    country   : ISO country code (e.g. "US") or "all".
    page      : Result page number (for pagination).
    days_back : How many days back to look (default 365).

    Returns
    -------
    Full JSON response dict containing 'ads', 'search_metadata', etc.
    """
    end_date   = datetime.utcnow()
    start_date = end_date - timedelta(days=days_back)

    params = {
        "engine":      "tiktok_ads_library",
        "q":           query,
        "country":     country,
        "time_period": f"{start_date.strftime('%Y-%m-%d')}..{end_date.strftime('%Y-%m-%d')}",
        "page":        page,
    }

    print(f"\n[TikTok Ads Library] Searching for: '{query}' | country={country} | page={page}")
    data = _get(params)
    return data


def fetch_tiktok_ads_all_pages(query: str, country: str = "all", max_pages: int = 5) -> list:
    """
    Iterate through multiple pages of TikTok ad results.

    Returns a flat list of all ad objects across pages.
    """
    all_ads = []
    page    = 1

    while page <= max_pages:
        data = fetch_tiktok_ads(query, country=country, page=page)
        ads  = data.get("ads", [])

        if not ads:
            print(f"  No more ads at page {page}. Stopping.")
            break

        all_ads.extend(ads)
        print(f"  Page {page}: fetched {len(ads)} ads (total so far: {len(all_ads)})")

        # SearchAPI returns a next_page_token when more pages exist
        if not data.get("pagination", {}).get("next_page_token"):
            print("  No next page token — reached the last page.")
            break

        page += 1

    return all_ads


# ── Meta Ad Library ──────────────────────────────────────────────────────────
def fetch_meta_ads(
    query: str,
    country: str = "ALL",
    ad_type: str = "ALL",
    page: int = 1,
) -> dict:
    """
    Fetch ads from the Meta (Facebook/Instagram) Ad Library.

    Parameters
    ----------
    query   : Keyword to search for.
    country : ISO country code (e.g. "US") or "ALL".
    ad_type : "ALL", "POLITICAL_AND_ISSUE_ADS", or "HOUSING_ADS".
    page    : Result page number.

    Returns
    -------
    Full JSON response dict containing 'ads', 'search_metadata', etc.
    """
    params = {
        "engine":   "meta_ad_library",
        "q":        query,
        "country":  country,
        "ad_type":  ad_type,
        "page":     page,
    }

    print(f"\n[Meta Ad Library] Searching for: '{query}' | country={country} | ad_type={ad_type} | page={page}")
    data = _get(params)
    return data


def fetch_meta_ads_all_pages(query: str, country: str = "ALL", max_pages: int = 5) -> list:
    """
    Iterate through multiple pages of Meta ad results.

    Returns a flat list of all ad objects across pages.
    """
    all_ads = []
    page    = 1

    while page <= max_pages:
        data = fetch_meta_ads(query, country=country, page=page)
        ads  = data.get("ads", [])

        if not ads:
            print(f"  No more ads at page {page}. Stopping.")
            break

        all_ads.extend(ads)
        print(f"  Page {page}: fetched {len(ads)} ads (total so far: {len(all_ads)})")

        if not data.get("pagination", {}).get("next_page_token"):
            print("  No next page token — reached the last page.")
            break

        page += 1

    return all_ads


# ── Summary Helpers ──────────────────────────────────────────────────────────
def summarize_tiktok_ads(ads: list) -> None:
    """Print a compact summary of TikTok ad results."""
    print(f"\n{'='*60}")
    print(f"TikTok Ads Summary  ({len(ads)} ads)")
    print(f"{'='*60}")
    for ad in ads[:10]:  # show first 10
        print(
            f"  [{ad.get('position', '?')}] "
            f"Advertiser: {ad.get('advertiser', 'N/A'):<30} "
            f"Audience: {ad.get('estimated_audience', 'N/A'):<15} "
            f"Last shown: {ad.get('last_shown_datetime', 'N/A')}"
        )
    if len(ads) > 10:
        print(f"  ... and {len(ads) - 10} more.")


def summarize_meta_ads(ads: list) -> None:
    """Print a compact summary of Meta ad results."""
    print(f"\n{'='*60}")
    print(f"Meta Ad Library Summary  ({len(ads)} ads)")
    print(f"{'='*60}")
    for ad in ads[:10]:  # show first 10
        page_name = ad.get("page_name") or ad.get("advertiser", "N/A")
        status    = ad.get("ad_delivery_status", "N/A")
        start     = ad.get("ad_delivery_start_time", "N/A")
        print(
            f"  [{ad.get('position', '?')}] "
            f"Page: {page_name:<30} "
            f"Status: {status:<15} "
            f"Started: {start}"
        )
    if len(ads) > 10:
        print(f"  ... and {len(ads) - 10} more.")


# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    # ── Single-page fetch examples ──────────────────────────────────────────
    tiktok_page1 = fetch_tiktok_ads(QUERY, country="US")
    meta_page1   = fetch_meta_ads(QUERY,   country="US")

    # Pretty-print first page of each
    print("\n--- TikTok (page 1 raw) ---")
    pretty(tiktok_page1)

    print("\n--- Meta (page 1 raw) ---")
    pretty(meta_page1)

    # ── Multi-page fetch examples (uncomment to enable) ─────────────────────
    # tiktok_all = fetch_tiktok_ads_all_pages(QUERY, country="US", max_pages=3)
    # summarize_tiktok_ads(tiktok_all)

    # meta_all = fetch_meta_ads_all_pages(QUERY, country="US", max_pages=3)
    # summarize_meta_ads(meta_all)

    # ── Quick summaries of first-page results ───────────────────────────────
    #summarize_tiktok_ads(tiktok_page1.get("ads", []))
    summarize_meta_ads(meta_page1.get("ads", []))

    # ── Save raw results to JSON ─────────────────────────────────────────────
    results = {
        "query":       QUERY,
        "fetched_at":  datetime.utcnow().isoformat(),
        "tiktok_ads":  tiktok_page1.get("ads", []),
        "meta_ads":    meta_page1.get("ads", []),
    }
    output_file = "ads_results.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\n✅ Results saved to {output_file}")


if __name__ == "__main__":
    main()
