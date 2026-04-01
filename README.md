# Video Ad Library

A Flask web app that fetches video ads from the **Meta Ad Library** (via [SearchAPI.io](https://www.searchapi.io/)) and displays them in a category-based browser UI inspired by Creatify.

## Project Structure

```
├── app.py                      # Flask server – serves UI and API
├── templates/index.html        # Frontend – dark theme, category pills, video grid
├── fetch_all_categories.py     # Pre-fetches video ads for all categories → categories/
├── download_videos.py          # Downloads thumbnails locally, builds final_categories.json
├── meta_ad_library_videos.py   # Core module – search & extract video ads from Meta Ad Library
├── meta_ad_library.py          # General Meta Ad Library API wrapper (keyword, page, location)
├── searchapi_ads_fetcher.py    # Multi-platform fetcher (TikTok + Meta)
├── categories/                 # Pre-fetched JSON files (one per category)
├── static/                     # Local assets (thumbnails, etc.)
├── requirements.txt            # Python dependencies
```

## Setup

```bash
pip install -r requirements.txt
```

Set your SearchAPI key in `meta_ad_library_videos.py`:
```python
API_KEY = "your_searchapi_key"
```

## Usage

### 1. Pre-fetch video ads by category

```bash
python fetch_all_categories.py
```

This fetches video ads for 26 categories from the Meta Ad Library API, deduplicates by both `ad_archive_id` and video URL, keeps the top 10 unique per category, and saves each to `categories/<name>.json`.

### 2. (Optional) Download thumbnails for offline mode

```bash
python download_videos.py
```

Downloads thumbnail images locally into `static/thumbs/` and generates `final_categories.json` with both local and online URLs.

### 3. Run the web app

```bash
python app.py
```

Open **http://localhost:5000** in your browser.

## Categories

All, Hook, Viral, SALE, Multi-Industry, Clothing, Accessories, Footwear, Beauty & Personal Care, Services, Apps, Physical Goods, Food & Beverage, Financial, Health, Tech & Electronics, Sports & Outdoor, Household Product, Home Improvement, Pets, Education, Billboards, New Year, UGC, Cinematic, Aesthetic, Avatar Swap

## API Endpoints

| Endpoint | Description |
|---|---|
| `GET /` | Serves the UI |
| `GET /api/videos?category=X` | Returns pre-fetched video records for a category |
| `GET /api/categories` | Returns the list of available categories |

## How It Works

1. `fetch_all_categories.py` calls the Meta Ad Library API (via SearchAPI.io) for each category's search query
2. Results are deduplicated globally by `ad_archive_id` and video URL
3. Each category's top 10 unique video ad records are saved as JSON
4. `app.py` loads all category JSONs at startup and serves them via a REST API
5. The frontend renders category pill buttons and a responsive video thumbnail grid
6. Clicking a video opens it in a modal player (streams from Facebook CDN)

## Tech Stack

- **Backend**: Python, Flask
- **Frontend**: HTML, Tailwind CSS, vanilla JS
- **API**: SearchAPI.io → Meta Ad Library
