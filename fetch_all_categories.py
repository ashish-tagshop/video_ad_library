"""
Pre-fetch video ads for each category, deduplicate, keep top 10 unique per
category, and save each as a separate JSON file in categories/ folder.
Uses meta_ad_library_videos.py functions.
"""

import json
import os
import time
from datetime import date
from meta_ad_library_videos import search_video_ads, build_video_records

# ── Category → search query mapping (all 27 categories) ─────────────────────
CATEGORY_QUERIES = {
    "Hook":                     "hook attention grabbing ad",
    "Viral":                    "viral trending advertisement",
    "SALE":                     "sale discount offer deal",
    "Multi-Industry":           "multi industry brand advertisement",
    "Clothing":                 "clothing fashion apparel",
    "Accessories":              "accessories jewelry watches bags",
    "Footwear":                 "shoes sneakers footwear",
    "Beauty & Personal Care":   "beauty skincare cosmetics",
    "Services":                 "services subscription SaaS",
    "Apps":                     "mobile app download install",
    "Physical Goods":           "physical goods product ecommerce",
    "Food & Beverage":          "food beverage drink restaurant",
    "Financial":                "finance banking investment insurance",
    "Health":                   "health wellness fitness supplement",
    "Tech & Electronics":       "tech electronics gadgets devices",
    "Sports & Outdoor":         "sports outdoor fitness athletic",
    "Household Product":        "household cleaning home essentials",
    "Home Improvement":         "home improvement furniture decor",
    "Pets":                     "pets dog cat pet supplies",
    "Education":                "education online course learning",
    "Billboards":               "billboard outdoor advertising",
    "New Year":                 "new year celebration holiday",
    "UGC":                      "UGC user generated content creator",
    "Cinematic":                "cinematic film production ad",
    "Aesthetic":                "aesthetic minimal design visual",
    "Avatar Swap":              "avatar AI face swap digital",
}

OUTPUT_DIR   = "categories"
MAX_PER_CAT  = 10


def fetch_category(name: str, query: str) -> list[dict]:
    """Fetch video ads for a single category query."""
    print(f"\n{'─'*60}")
    print(f"Category: {name}  (query: '{query}')")
    print(f"{'─'*60}")

    resp = search_video_ads(
        query,
        country="US",
        active_status="active",
        sort_by="most_recent",
        start_date="2024-01-01",
        end_date=str(date.today()),
        platforms="facebook,instagram",
    )

    ads = resp.get("ads", [])
    print(f"  Got {len(ads)} ads from first page")

    records = build_video_records(ads)
    return records


def save_category(name: str, records: list[dict]) -> None:
    """Save a category's records to categories/<name>.json."""
    safe_name = name.replace("&", "and").replace(" ", "_").lower()
    path = os.path.join(OUTPUT_DIR, f"{safe_name}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, default=str)
    print(f"  💾 Saved {len(records)} records → {path}")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    seen_ids: set[str] = set()       # global dedup by ad_archive_id
    seen_urls: set[str] = set()      # global dedup by video URL
    all_records: list[dict] = []     # for "All"

    for category, query in CATEGORY_QUERIES.items():
        records = fetch_category(category, query)

        # Deduplicate: skip ads with same id OR same video URL
        unique = []
        for rec in records:
            aid = rec.get("ad_archive_id")
            # Collect all video URLs from this record
            vid_urls = set()
            for v in rec.get("videos", []):
                url = v.get("hd_url") or v.get("sd_url")
                if url:
                    vid_urls.add(url)

            # Skip if ad_id already seen or ANY video URL already seen
            if aid and aid in seen_ids:
                continue
            if vid_urls & seen_urls:
                continue

            if aid:
                seen_ids.add(aid)
            seen_urls.update(vid_urls)
            unique.append(rec)

            if len(unique) >= MAX_PER_CAT:
                break

        print(f"  Unique (after dedup): {len(unique)}")

        save_category(category, unique)
        all_records.extend(unique)

        # Be polite to the API
        time.sleep(1)

    # "All" = every unique video across all categories (uncapped)
    save_category("All", all_records)

    print(f"\n✅  Done! {len(CATEGORY_QUERIES)} categories + All")
    print(f"   Total unique videos: {len(all_records)}")
    print(f"   Output folder: {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
