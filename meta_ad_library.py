"""
Meta Ad Library API – SearchAPI.io
===================================
Docs: https://www.searchapi.io/docs/meta-ad-library-api

Install:
    pip install requests

Usage:
    Set API_KEY below, then:
        python meta_ad_library.py
"""

import json
import os
import requests
from datetime import date
from dotenv import load_dotenv

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
API_KEY  = os.environ.get("SEARCHAPI_KEY", "")
BASE_URL = "https://www.searchapi.io/api/v1/search"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type":  "application/json",
}


# ─────────────────────────────────────────────────────────────────────────────
# Core fetch helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get(params: dict) -> dict:
    """GET request – used for the first page (no large token yet)."""
    params = {**params, "api_key": API_KEY}
    r = requests.get(BASE_URL, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def _post(payload: dict) -> dict:
    """
    POST request – required when next_page_token grows large (8 KB+).
    The docs recommend POST to avoid 413 / 414 URI-too-long errors.
    """
    r = requests.post(BASE_URL, headers=HEADERS, json=payload, timeout=30)
    r.raise_for_status()
    return r.json()


# ─────────────────────────────────────────────────────────────────────────────
# 1. Search by keyword  →  q
# ─────────────────────────────────────────────────────────────────────────────

def search_by_keyword(
    query: str,
    *,
    country: str        = "ALL",
    ad_type: str        = "all",        # all | political_and_issue_ads | housing_ads | employment_ads | credit_ads
    active_status: str  = "active",     # active | inactive | all
    media_type: str     = "all",        # all | video | image | meme | image_and_meme | none
    platforms: str      = "",           # comma-sep: facebook,instagram,audience_network,messenger,threads
    sort_by: str        = "impressions_high_to_low",  # impressions_high_to_low | most_recent
    start_date: str     = "",           # YYYY-MM-DD
    end_date: str       = "",           # YYYY-MM-DD
    content_languages: str = "",        # comma-sep language codes
) -> dict:
    """
    Fetch ads matching a keyword from the Meta Ad Library.

    Returns the full first-page response dict.
    """
    params = {
        "engine":       "meta_ad_library",
        "q":            query,
        "country":      country,
        "ad_type":      ad_type,
        "active_status": active_status,
        "media_type":   media_type,
        "sort_by":      sort_by,
    }
    if platforms:         params["platforms"]          = platforms
    if start_date:        params["start_date"]         = start_date
    if end_date:          params["end_date"]           = end_date
    if content_languages: params["content_languages"]  = content_languages

    print(f"\n[Meta] keyword='{query}' | country={country} | ad_type={ad_type} | status={active_status}")
    return _get(params)


# ─────────────────────────────────────────────────────────────────────────────
# 2. Search by page_id  →  page_id
#    Returns extra blocks: ad_library_page_info + page
# ─────────────────────────────────────────────────────────────────────────────

def search_by_page(
    page_id: str,
    *,
    query: str   = "",   # optional keyword filter within the page
    country: str = "ALL",
    active_status: str = "all",
) -> dict:
    """
    Fetch all ads for a specific Facebook Page by its page_id.

    Tip: find a page_id via the Meta Ad Library Page Search API:
         https://www.searchapi.io/docs/meta-ad-library-page-search-api
    """
    params: dict = {
        "engine":        "meta_ad_library",
        "page_id":       page_id,
        "country":       country,
        "active_status": active_status,
    }
    if query:
        params["q"] = query

    print(f"\n[Meta] page_id={page_id} | country={country} | status={active_status}")
    return _get(params)


# ─────────────────────────────────────────────────────────────────────────────
# 3. Search by location  →  location_id + location_name + location_type
#    Useful for housing / employment / credit ad types
# ─────────────────────────────────────────────────────────────────────────────

def search_by_location(
    location_id: str,
    location_name: str,
    location_type: str,          # e.g. "CITY", "STATE", "COUNTRY"
    *,
    country: str  = "ALL",
    ad_type: str  = "housing_ads",
    query: str    = "",
) -> dict:
    """
    Fetch ads targeting a specific geographic location.

    All three location_* values can be found via the Page Search API.
    """
    params: dict = {
        "engine":        "meta_ad_library",
        "location_id":   location_id,
        "location_name": location_name,
        "location_type": location_type,
        "country":       country,
        "ad_type":       ad_type,
    }
    if query:
        params["q"] = query

    print(f"\n[Meta] location='{location_name}' ({location_type}) | ad_type={ad_type}")
    return _get(params)


# ─────────────────────────────────────────────────────────────────────────────
# Pagination helper  (uses POST for large tokens, per docs recommendation)
# ─────────────────────────────────────────────────────────────────────────────

def paginate(
    first_response: dict,
    base_params: dict,
    *,
    max_pages: int = 5,
) -> list:
    """
    Collect ads across multiple pages.

    - Page 1  : already in `first_response`
    - Page 2+ : sent via POST (token can exceed 8 KB)

    Parameters
    ----------
    first_response : The dict returned by any search_by_* function.
    base_params    : The original params dict used for that first call
                     (engine, q / page_id / location_id, filters …).
    max_pages      : Safety cap on how many pages to fetch.

    Returns
    -------
    Flat list of all ad dicts collected.
    """
    all_ads = list(first_response.get("ads", []))
    token   = first_response.get("pagination", {}).get("next_page_token")
    page    = 1

    print(f"  Page 1: {len(all_ads)} ads")

    while token and page < max_pages:
        page += 1
        payload = {**base_params, "engine": "meta_ad_library", "next_page_token": token}
        data    = _post(payload)
        ads     = data.get("ads", [])

        if not ads:
            print(f"  Page {page}: no ads returned – stopping.")
            break

        all_ads.extend(ads)
        token = data.get("pagination", {}).get("next_page_token")
        print(f"  Page {page}: {len(ads)} ads  (running total: {len(all_ads)})")

        if not token:
            print("  Reached last page.")
            break

    return all_ads


# ─────────────────────────────────────────────────────────────────────────────
# Output helpers
# ─────────────────────────────────────────────────────────────────────────────

def print_summary(ads: list, label: str = "Results") -> None:
    print(f"\n{'='*65}")
    print(f"{label}  ({len(ads)} ads)")
    print(f"{'='*65}")
    for ad in ads[:10]:
        snap      = ad.get("snapshot", {})
        page_name = snap.get("page_name") or ad.get("page_name", "N/A")
        body_text = (snap.get("body") or {}).get("text", "")[:60]
        platforms = ", ".join(ad.get("publisher_platform", []))
        active    = "✅ active" if ad.get("is_active") else "❌ inactive"
        print(
            f"  [{ad.get('ad_archive_id', '?')}] "
            f"{page_name:<28} {active:<12} "
            f"platforms: {platforms}\n"
            f"      body: {body_text!r}"
        )
    if len(ads) > 10:
        print(f"  … and {len(ads) - 10} more ads.")


def save_json(data, filename: str) -> None:
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    print(f"\n✅  Saved → {filename}")


# ─────────────────────────────────────────────────────────────────────────────
# Main – demo of all three search modes
# ─────────────────────────────────────────────────────────────────────────────

def main():
    results = {}

    # ── 1. Keyword search ─────────────────────────────────────────────────────
    kw_resp = search_by_keyword(
        "nike air",
        country        = "US",
        ad_type        = "all",
        active_status  = "active",
        media_type     = "all",
        platforms      = "facebook,instagram",
        sort_by        = "impressions_high_to_low",
        start_date     = "2024-01-01",
        end_date       = str(date.today()),
    )

    print(f"  Total results reported: {kw_resp.get('search_information', {}).get('total_results', '?')}")

    # Paginate up to 3 pages
    kw_ads = paginate(
        kw_resp,
        base_params = {
            "q": "nike air", "country": "US", "ad_type": "all",
            "active_status": "active", "platforms": "facebook,instagram",
        },
        max_pages = 3,
    )
    print_summary(kw_ads, label="Keyword: 'nike air'")
    results["keyword_search"] = kw_ads

    # ── 2. Page-ID search (SNIPES USA example from the docs) ──────────────────
    page_resp = search_by_page(
        page_id       = "80379486838",   # SNIPES USA
        active_status = "all",
    )

    page_info = page_resp.get("search_information", {}).get("ad_library_page_info", {})
    print(f"\n  Page info: {page_info.get('page_name')} | "
          f"likes={page_info.get('likes')} | "
          f"ig_followers={page_info.get('ig_followers')}")

    page_ads = paginate(
        page_resp,
        base_params = {"page_id": "80379486838", "active_status": "all"},
        max_pages   = 2,
    )
    print_summary(page_ads, label="Page: SNIPES USA")
    results["page_search"] = page_ads

    # ── 3. Location search (London housing ads, from the docs) ────────────────
    loc_resp = search_by_location(
        location_id   = "106078429431815",
        location_name = "London, United Kingdom",
        location_type = "CITY",
        country       = "gb",
        ad_type       = "housing_ads",
    )

    loc_ads = paginate(
        loc_resp,
        base_params = {
            "location_id":   "106078429431815",
            "location_name": "London, United Kingdom",
            "location_type": "CITY",
            "country":       "gb",
            "ad_type":       "housing_ads",
        },
        max_pages = 2,
    )
    print_summary(loc_ads, label="Location: London housing ads")
    results["location_search"] = loc_ads

    # ── Save everything ───────────────────────────────────────────────────────
    save_json(results, "meta_ads_results.json")


if __name__ == "__main__":
    main()
