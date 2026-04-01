"""
Meta Ad Library – Video Fetcher
================================
Docs:
  Search API  → https://www.searchapi.io/docs/meta-ad-library-api
  Ad Details  → https://www.searchapi.io/docs/meta-ad-library-ad-details-api

Flow:
  1. Search Meta Ad Library with media_type=video  → get ad list
  2. For each ad, extract video URLs from snapshot.videos
  3. Optionally call Ad Details API for EU/UK transparency + audience data
  4. Save all video records to JSON

Install:
    pip install requests

Usage:
    Set API_KEY below, then:
        python meta_ad_library_videos.py
"""

import json
import os
import requests
from datetime import date
from typing import Optional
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
# Low-level request helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get(params: dict) -> dict:
    params = {**params, "api_key": API_KEY}
    r = requests.get(BASE_URL, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def _post(payload: dict) -> dict:
    """Used for pagination when next_page_token grows > 8 KB."""
    r = requests.post(BASE_URL, headers=HEADERS, json=payload, timeout=30)
    r.raise_for_status()
    return r.json()


# ─────────────────────────────────────────────────────────────────────────────
# Step 1 – Search for VIDEO ads
# ─────────────────────────────────────────────────────────────────────────────

def search_video_ads(
    query: str,
    *,
    country: str       = "ALL",
    active_status: str = "active",         # active | inactive | all
    sort_by: str       = "most_recent",    # most_recent | impressions_high_to_low
    start_date: str    = "",               # YYYY-MM-DD
    end_date: str      = "",               # YYYY-MM-DD
    platforms: str     = "",               # facebook,instagram,audience_network,…
    ad_type: str       = "all",
) -> dict:
    """
    Search Meta Ad Library filtered to VIDEO ads only.
    Returns the raw first-page response.
    """
    params: dict = {
        "engine":        "meta_ad_library",
        "q":             query,
        "country":       country,
        "media_type":    "video",           # ← key filter
        "active_status": active_status,
        "sort_by":       sort_by,
        "ad_type":       ad_type,
    }
    if start_date: params["start_date"] = start_date
    if end_date:   params["end_date"]   = end_date
    if platforms:  params["platforms"]  = platforms

    print(f"\n[Search] query='{query}' | country={country} | media_type=video | status={active_status}")
    return _get(params)


def search_video_ads_by_page(
    page_id: str,
    *,
    country: str       = "ALL",
    active_status: str = "all",
) -> dict:
    """Fetch all VIDEO ads from a specific Facebook Page."""
    params = {
        "engine":        "meta_ad_library",
        "page_id":       page_id,
        "media_type":    "video",
        "active_status": active_status,
        "country":       country,
    }
    print(f"\n[Search] page_id={page_id} | media_type=video | status={active_status}")
    return _get(params)


# ─────────────────────────────────────────────────────────────────────────────
# Pagination helper
# ─────────────────────────────────────────────────────────────────────────────

def collect_all_pages(first_response: dict, base_params: dict, max_pages: int = 5) -> list[dict]:
    """
    Iterates pages and returns a flat list of all ad dicts.
    Uses POST for page 2+ to handle large next_page_token values.
    """
    all_ads = list(first_response.get("ads", []))
    token   = first_response.get("pagination", {}).get("next_page_token")
    page    = 1

    total = first_response.get("search_information", {}).get("total_results", "?")
    print(f"  Page 1: {len(all_ads)} ads  (total reported: {total})")

    while token and page < max_pages:
        page   += 1
        payload = {**base_params, "engine": "meta_ad_library", "next_page_token": token}
        data    = _post(payload)
        ads     = data.get("ads", [])

        if not ads:
            print(f"  Page {page}: empty – stopping.")
            break

        all_ads.extend(ads)
        token = data.get("pagination", {}).get("next_page_token")
        print(f"  Page {page}: {len(ads)} ads  (running total: {len(all_ads)})")

        if not token:
            print("  Reached last page.")
            break

    return all_ads


# ─────────────────────────────────────────────────────────────────────────────
# Step 2 – Extract video URLs from an ad's snapshot
# ─────────────────────────────────────────────────────────────────────────────

def extract_videos_from_ad(ad: dict) -> list[dict]:
    """
    Parse the snapshot block of a single ad and return a list of video records.

    Each ad can contain:
      snapshot.videos[]        – top-level video(s)
      snapshot.cards[].videos  – carousel cards each with a video

    Each video object typically has:
      video_hd_url   – high-definition MP4
      video_sd_url   – standard-definition MP4
      video_preview_image_url – thumbnail
    """
    snap   = ad.get("snapshot", {})
    videos = []

    def _add(v: dict, source: str):
        hd  = v.get("video_hd_url")
        sd  = v.get("video_sd_url")
        url = hd or sd                    # prefer HD, fall back to SD
        if url:
            videos.append({
                "source":     source,
                "hd_url":     hd,
                "sd_url":     sd,
                "thumbnail":  v.get("video_preview_image_url"),
                "has_hd":     bool(hd),
            })

    # Top-level videos array
    for v in snap.get("videos", []):
        _add(v, source="top_level")

    # Carousel card videos
    for i, card in enumerate(snap.get("cards", [])):
        for v in card.get("videos", []):
            _add(v, source=f"card_{i}")

    return videos


def build_video_records(ads: list[dict]) -> list[dict]:
    """
    For every ad in the list, extract all video URLs and combine with ad metadata.
    Returns only ads that actually contain at least one video URL.
    """
    records = []
    skipped = 0

    for ad in ads:
        snap   = ad.get("snapshot", {})
        videos = extract_videos_from_ad(ad)

        if not videos:
            skipped += 1
            continue

        records.append({
            # Ad identifiers
            "ad_archive_id":    ad.get("ad_archive_id"),
            "page_id":          ad.get("page_id"),
            "ad_details_token": ad.get("ad_details_token"),   # use for Ad Details API

            # Page / advertiser info
            "page_name":        ad.get("page_name") or snap.get("page_name"),
            "page_profile_url": snap.get("page_profile_uri"),
            "page_categories":  snap.get("page_categories", []),
            "page_likes":       snap.get("page_like_count"),

            # Ad content
            "body_text":        (snap.get("body") or {}).get("text", ""),
            "title":            snap.get("title", ""),
            "cta_text":         snap.get("cta_text", ""),
            "link_url":         snap.get("link_url", ""),
            "display_format":   snap.get("display_format", ""),

            # Delivery info
            "is_active":          ad.get("is_active"),
            "start_date":         ad.get("start_date"),
            "end_date":           ad.get("end_date"),
            "publisher_platform": ad.get("publisher_platform", []),
            "total_active_time":  ad.get("total_active_time"),

            # ── Video URLs ────────────────────────────────────────
            "video_count": len(videos),
            "videos":      videos,
        })

    print(f"\n  Extracted videos from {len(records)} ads  ({skipped} ads had no video URL)")
    return records


# ─────────────────────────────────────────────────────────────────────────────
# Step 3 – Ad Details API (EU/UK transparency, audience insights)
# ─────────────────────────────────────────────────────────────────────────────

def get_ad_details(
    ad_archive_id: str,
    *,
    ad_details_token: Optional[str] = None,
    page_id: Optional[str]          = None,
    country: Optional[str]          = None,
    is_political: bool               = False,
) -> dict:
    """
    Fetch EU/UK transparency and audience data for a single ad.

    Prefer passing ad_details_token (obtained from search results) –
    it encodes ad_archive_id, page_id, country, and is_political in one value.
    """
    params: dict = {
        "engine":       "meta_ad_library_ad_details",
        "ad_archive_id": ad_archive_id,
    }
    if ad_details_token: params["ad_details_token"] = ad_details_token
    if page_id:          params["page_id"]          = page_id
    if country:          params["country"]           = country
    if is_political:     params["is_political"]      = "true"

    return _get(params)


def enrich_with_ad_details(records: list[dict], *, max_ads: int = 10, country: Optional[str] = None) -> list[dict]:
    """
    Call Ad Details API for up to `max_ads` records and merge the response
    into each record under the key 'ad_details'.

    max_ads is capped to avoid excessive API usage during testing.
    """
    print(f"\n[Ad Details] Enriching up to {max_ads} ads …")
    enriched = 0

    for rec in records[:max_ads]:
        ad_id = rec.get("ad_archive_id")
        token = rec.get("ad_details_token")

        if not ad_id:
            continue

        try:
            details = get_ad_details(
                ad_id,
                ad_details_token = token,
                page_id          = rec.get("page_id") if country else None,
                country          = country,
            )
            rec["ad_details"] = details
            enriched += 1
            print(f"  ✓ {ad_id} – {rec.get('page_name', '?')}")
        except requests.HTTPError as e:
            rec["ad_details"] = {"error": str(e)}
            print(f"  ✗ {ad_id} – HTTP {e.response.status_code}")

    print(f"  Enriched {enriched} ads.")
    return records


# ─────────────────────────────────────────────────────────────────────────────
# Output helpers
# ─────────────────────────────────────────────────────────────────────────────

def print_video_summary(records: list[dict]) -> None:
    print(f"\n{'='*70}")
    print(f"Video Ads Found: {len(records)}")
    print(f"{'='*70}")
    for rec in records[:15]:
        status   = "✅" if rec.get("is_active") else "❌"
        platform = ", ".join(rec.get("publisher_platform", []))
        print(f"\n  {status} [{rec['ad_archive_id']}] {rec.get('page_name', 'N/A')}")
        print(f"     Platform : {platform}")
        print(f"     Format   : {rec.get('display_format', 'N/A')}")
        print(f"     Body     : {rec.get('body_text', '')[:80]!r}")
        for i, v in enumerate(rec.get("videos", []), 1):
            hd  = "HD ✓" if v.get("has_hd") else "SD only"
            url = v.get("hd_url") or v.get("sd_url") or "—"
            print(f"     Video {i}  : [{hd}] {url[:90]}")

    if len(records) > 15:
        print(f"\n  … and {len(records) - 15} more.")


def save_json(data, filename: str) -> None:
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    print(f"\n✅  Saved → {filename}  ({os.path.getsize(filename):,} bytes)")


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main():

    # ── 1. Search for video ads by keyword ───────────────────────────────────
    resp = search_video_ads(
        "nike",
        country       = "US",
        active_status = "active",
        sort_by       = "most_recent",
        start_date    = "2024-01-01",
        end_date      = str(date.today()),
        platforms     = "facebook,instagram",
    )

    # Paginate up to 3 pages
    base_params = {
        "q":             "nike",
        "country":       "US",
        "media_type":    "video",
        "active_status": "active",
        "sort_by":       "most_recent",
        "platforms":     "facebook,instagram",
    }
    all_ads = collect_all_pages(resp, base_params, max_pages=3)

    # ── 2. Extract video URLs ─────────────────────────────────────────────────
    video_records = build_video_records(all_ads)

    # ── 3. Print summary ──────────────────────────────────────────────────────
    print_video_summary(video_records)

    # ── 4. Enrich with Ad Details (EU transparency, audience breakdown) ───────
    #       Pass country="US" for US-specific transparency data.
    #       Remove or set max_ads higher once you're past testing.
    video_records = enrich_with_ad_details(video_records, max_ads=5, country="US")

    # ── 5. Save results ───────────────────────────────────────────────────────
    save_json(video_records, "meta_video_ads.json")

    # ── Bonus: search by page_id ──────────────────────────────────────────────
    # Uncomment below to pull all video ads from a specific page (e.g. Nike)
    #
    # page_resp = search_video_ads_by_page("15087023444", active_status="all")
    # page_ads  = collect_all_pages(
    #     page_resp,
    #     base_params={"page_id": "15087023444", "media_type": "video", "active_status": "all"},
    #     max_pages=3,
    # )
    # page_videos = build_video_records(page_ads)
    # print_video_summary(page_videos)
    # save_json(page_videos, "meta_page_video_ads.json")


if __name__ == "__main__":
    main()
