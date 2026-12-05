# Makurdi Explorer

A tourism and hospitality promotion website for Makurdi, Benue State, Nigeria.
Visitors can find hotels, food spots, attractions and events, read reviews, and call or
WhatsApp a business directly. Business owners can submit places; an admin approves them.

## Prerequisites
- Python 3.10 or newer

## Setup and run
```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Open http://127.0.0.1:8000

Admin page: `http://127.0.0.1:8000/admin?key=changeme`
Change the key before real use: set the `ADMIN_KEY` environment variable.

## Run tests
```
python -m unittest discover -s tests -v
```

## Features
- Home page with a rotating photo background (put photos in static/images/hero1-4.jpg)
- Hotels, Food, Attractions and Events pages with pictures, a jump-to dropdown and a location filter
- Food page with popular dishes; Attractions page with distance from Makurdi
- Distance and drive-time calculator between towns (estimates, confirm with Google Maps)
- Street address with an Open in Google Maps link, and a menu / price list photo
- Photo upload for new places (jpg/png/webp, max 2 MB, checked for real image content)
- Search and filter by text, category, area and max price
- Reviews and ratings (1 to 5) with duplicate-review protection
- Business submission with admin approval
- Call and WhatsApp buttons
- Culture corner
- Light, mobile-friendly pages

## Error handling and edge cases
- Empty or space-only search works; bad price filter is ignored with a message
- Unknown pages and bad listing IDs show a friendly 404 page
- Invalid rating, phone number, price or category is rejected with a clear message
- Duplicate places and duplicate reviews are blocked
- All user text is HTML-escaped (protects against `<script>` injection)
- Database errors show a "try again" page instead of crashing

## Known limits
- Listings come from public sources; verify every name, phone, price and opening status before you publish
- Distances are estimates (straight line x 1.3, 50 km/h), only for towns listed in TOWNS
- No photos, login accounts or payments
- Admin protection is a simple shared key, not full authentication
- SQLite is for small traffic; use PostgreSQL for growth

## Future plans
Photo upload, Tiv/Hausa/English language options, event calendar, map view, user accounts.

## Adding real photos (important)
Save photos you took, or photos you have permission to use, into these folders:
- Home page background: `static/images/hero1.jpg` to `hero4.jpg`
- Place photo: `static/places/<place-name-slug>.jpg` (example: `static/places/hallydays-hotel-resort.jpg`)
- Menu or price list: `static/menus/<place-name-slug>.jpg`

Open `/admin/photos?key=YOUR_KEY` to see the exact file name each place needs and which ones are still missing.
Photos under 500 KB load fastest on weak networks.
