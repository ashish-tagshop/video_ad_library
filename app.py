"""
Flask app – Video Ad Library category browser.
Reads pre-fetched data from categories/ folder and serves a UI.
"""

import json
import os
import glob
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# ── Load pre-fetched data from categories/ folder at startup ─────────────────
CATEGORIES_DIR = "categories"
CATEGORY_DATA: dict[str, list[dict]] = {}

# Category display order (matches the screenshot)
CATEGORY_ORDER = [
    "All", "Hook", "Viral", "SALE", "Multi-Industry", "Clothing", "Accessories",
    "Footwear", "Beauty & Personal Care", "Services", "Apps", "Physical Goods",
    "Food & Beverage", "Financial", "Health", "Tech & Electronics",
    "Sports & Outdoor", "Household Product", "Home Improvement", "Pets",
    "Education", "Billboards", "New Year", "UGC", "Cinematic", "Aesthetic",
    "Avatar Swap",
]

# Build reverse mapping: filename stem → display name
def _display_name(filename_stem: str) -> str:
    """Convert e.g. 'beauty_and_personal_care' → 'Beauty & Personal Care'."""
    name = filename_stem.replace("_and_", " & ").replace("-", "-").replace("_", " ").title()
    # Fix known casing
    name = name.replace("Ugc", "UGC").replace("Sale", "SALE").replace("Multi-industry", "Multi-Industry")
    if name.startswith("_"):
        name = name[1:]
    return name

for filepath in glob.glob(os.path.join(CATEGORIES_DIR, "*.json")):
    stem = os.path.splitext(os.path.basename(filepath))[0]
    display = _display_name(stem)
    with open(filepath, "r", encoding="utf-8") as f:
        CATEGORY_DATA[display] = json.load(f)

# Build ordered list (only include categories that have data files)
CATEGORIES = [c for c in CATEGORY_ORDER if c in CATEGORY_DATA]
# Add any extras not in the order list
for c in CATEGORY_DATA:
    if c not in CATEGORIES:
        CATEGORIES.append(c)


@app.route("/")
def index():
    return render_template("index.html", categories=CATEGORIES)


@app.route("/api/videos")
def api_videos():
    category = request.args.get("category", "All")
    records = CATEGORY_DATA.get(category, [])
    return jsonify({"category": category, "count": len(records), "records": records})


@app.route("/api/categories")
def api_categories():
    return jsonify({"categories": CATEGORIES})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
