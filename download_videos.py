"""
Download thumbnails for each category from the existing categories/ JSON files
into static/thumbs/<category>/, then build final_categories.json with both
local and online URLs for each video record.

Thumbnails are small (~50KB) so they fit on disk easily.
Videos remain online-only (FB CDN files are 50-200MB each).
"""

import json
import os
import requests

CATEGORIES_DIR = "categories"
THUMBS_DIR = "static/thumbs"
OUTPUT_FILE = "final_categories.json"

# Category display order
CATEGORY_ORDER = [
    "All", "Hook", "Viral", "SALE", "Multi-Industry", "Clothing", "Accessories",
    "Footwear", "Beauty & Personal Care", "Services", "Apps", "Physical Goods",
    "Food & Beverage", "Financial", "Health", "Tech & Electronics",
    "Sports & Outdoor", "Household Product", "Home Improvement", "Pets",
    "Education", "Billboards", "New Year", "UGC", "Cinematic", "Aesthetic",
    "Avatar Swap",
]


def safe_folder_name(name: str) -> str:
    return name.replace("&", "and").replace(" ", "_").lower()


def display_name_from_stem(stem: str) -> str:
    name = stem.replace("_and_", " & ").replace("-", "-").replace("_", " ").title()
    name = name.replace("Ugc", "UGC").replace("Sale", "SALE").replace("Multi-industry", "Multi-Industry")
    if name.startswith("_"):
        name = name[1:]
    return name


def download_file(url: str, dest_path: str) -> bool:
    """Download a file. Returns True on success."""
    try:
        r = requests.get(url, stream=True, timeout=30)
        r.raise_for_status()
        with open(dest_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
        size_kb = os.path.getsize(dest_path) / 1024
        print(f"    ✅ Thumb ({size_kb:.0f} KB) → {dest_path}")
        return True
    except Exception as e:
        print(f"    ❌ Failed: {e}")
        if os.path.exists(dest_path):
            os.remove(dest_path)
        return False


def process_category(cat_name: str, records: list[dict]) -> list[dict]:
    """Download thumbnails for a category and return enriched records."""
    folder = safe_folder_name(cat_name)
    cat_thumb_dir = os.path.join(THUMBS_DIR, folder)
    os.makedirs(cat_thumb_dir, exist_ok=True)

    enriched = []

    for rec in records:
        new_videos = []
        for i, v in enumerate(rec.get("videos", [])):
            online_video_url = v.get("hd_url") or v.get("sd_url") or ""
            online_thumb_url = v.get("thumbnail") or ""
            local_thumb = ""

            # Download thumbnail locally
            if online_thumb_url:
                ad_id = rec.get("ad_archive_id", "unknown")
                filename = f"{ad_id}_{i}.jpg"
                dest = os.path.join(cat_thumb_dir, filename)

                if os.path.exists(dest):
                    local_thumb = f"/static/thumbs/{folder}/{filename}"
                else:
                    if download_file(online_thumb_url, dest):
                        local_thumb = f"/static/thumbs/{folder}/{filename}"

            new_videos.append({
                **v,
                "online_video_url": online_video_url,
                "online_thumb_url": online_thumb_url,
                "local_thumb": local_thumb,
            })

        enriched.append({
            **rec,
            "videos": new_videos,
            "has_local": any(v.get("local_thumb") for v in new_videos),
        })

    return enriched


def main():
    os.makedirs(THUMBS_DIR, exist_ok=True)

    # Load all category JSONs (skip all.json, rebuild it)
    cat_files = {}
    for f in sorted(os.listdir(CATEGORIES_DIR)):
        if not f.endswith(".json") or f == "all.json":
            continue
        stem = os.path.splitext(f)[0]
        display = display_name_from_stem(stem)
        with open(os.path.join(CATEGORIES_DIR, f)) as fh:
            cat_files[display] = json.load(fh)

    final: dict[str, list[dict]] = {}
    all_records: list[dict] = []

    # Process in order
    ordered = [c for c in CATEGORY_ORDER if c in cat_files and c != "All"]
    for extra in cat_files:
        if extra not in ordered and extra != "All":
            ordered.append(extra)

    for cat_name in ordered:
        records = cat_files[cat_name]
        print(f"\n{'─'*60}")
        print(f"Category: {cat_name} ({len(records)} records)")
        print(f"{'─'*60}")

        enriched = process_category(cat_name, records)
        final[cat_name] = enriched
        all_records.extend(enriched)

    # "All" = union of all categories
    final["All"] = all_records

    # Save
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final, f, indent=2, default=str)

    total_local = sum(1 for r in all_records if r.get("has_local"))
    print(f"\n✅ Saved {OUTPUT_FILE}")
    print(f"   Categories: {len(final)}")
    print(f"   Total records: {len(all_records)}")
    print(f"   Records with local video: {total_local}")


if __name__ == "__main__":
    main()
