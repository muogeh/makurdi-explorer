"""Makurdi Explorer - tourism and hospitality promotion platform for Makurdi, Benue State."""
import html
import math
import os
import re
import sqlite3
import urllib.parse
import uuid

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

DB_PATH = os.environ.get("DB_PATH", "makurdi.db")
ADMIN_KEY = os.environ.get("ADMIN_KEY", "changeme")
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "static/uploads")
CATEGORIES = ["Hotel", "Food", "Attraction", "Recreation", "Event"]
PLURAL = {"Hotel": "Hotels", "Food": "Food", "Attraction": "Attractions", "Recreation": "Recreation", "Event": "Events"}
SLUGS = {"hotels": "Hotel", "food": "Food", "attractions": "Attraction", "recreation": "Recreation", "events": "Event"}
ICONS = {"Hotel": "&#127976;", "Food": "&#127858;", "Attraction": "&#127966;", "Recreation": "&#127958;", "Event": "&#127881;"}
# Town coordinates (lat, lng) from public sources. Add more towns here after you verify them.
TOWNS = {
    "Makurdi": (7.7306, 8.5361),
    "Gboko": (7.3278, 8.9953),
    "Otukpo": (7.1931, 8.1464),
    "Katsina-Ala": (7.1667, 9.2833),
}
MAX_IMAGE_BYTES = 2 * 1024 * 1024

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs("static/images", exist_ok=True)
app = FastAPI(title="Makurdi Explorer")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


# ---------- database ----------
def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


SEEDS = [
    # (name, category, area, town, address, phone, description)
    # Hotels (addresses from public listings; phone shown only where one clear source exists)
    ("Benue Hotels & Resort", "Hotel", "Old GRA, Makurdi", "Makurdi", "5/7 Ahmadu Bello Way, Old GRA, Makurdi", "",
     "Large hotel with banquet and conference halls. Sources give different phone numbers, so call to confirm."),
    ("Hallydays Hotel & Resort", "Hotel", "Ankpa Quarters, Makurdi", "Makurdi", "16 Danel Shinyi Street, Ankpa Quarters, Makurdi", "08138686868",
     "Hotel and resort listed as always open."),
    ("Benue Metropolitan Hotel", "Hotel", "Makurdi", "Makurdi", "10 Abubakar Atiku Road, Makurdi", "",
     "Lodging, bar and conference facilities."),
    ("Grand Stevoo International Hotels", "Hotel", "Naka Road, Makurdi", "Makurdi", "Plot BA 707, Naka Road, Makurdi", "",
     "Air-conditioned rooms listed in public directories."),
    ("Kimbis International Hotel", "Hotel", "Walmayo, Makurdi", "Makurdi", "Old Otukpo Road, Walmayo, Makurdi", "",
     "Hotel on Old Otukpo Road."),
    ("Kyabiz Hotel", "Hotel", "Gboko Road, Makurdi", "Makurdi", "Km 3 Gboko Road, Makurdi", "",
     "Hotel with bar and restaurant on Gboko Road."),
    ("Tyeku Suites and Garden", "Hotel", "Ankpa Quarters, Makurdi", "Makurdi", "Ankpa Quarter Road, Makurdi", "",
     "Accommodation, food, drinks and hall rentals."),
    ("Zaginas Suites", "Hotel", "High Level, Makurdi", "Makurdi", "2 Jumbo Lane, Hudco Quarters, High Level, Makurdi", "",
     "Accommodation and food services."),
    ("Linson Guest House", "Hotel", "High Level, Makurdi", "Makurdi", "17 Balewa Crescent, High Level, Makurdi", "",
     "Guest house in High Level."),
    ("Doo Palace Hotel", "Hotel", "Makurdi", "Makurdi", "No. 1 Father Hunter Street, beside Assembly Quarters, Makurdi", "",
     "Hotel listed in public directories."),
    ("Olive Castle Resort Hotel", "Hotel", "High Level, Makurdi", "Makurdi", "1 Olive Castle Close, High Level, Makurdi", "",
     "Resort hotel in High Level."),
    ("Metro Prime Hotel", "Hotel", "Makurdi", "Makurdi", "1 I.D.S. Close, Makurdi", "", "Hotel listed in public directories."),
    ("Soweto Beniscot Hotel", "Hotel", "New GRA, Makurdi", "Makurdi", "11 Victor Malu Road, New GRA, Makurdi", "", "Hotel in New GRA."),
    ("Aondo-Yavenga Guest House", "Hotel", "Gboko Road, Makurdi", "Makurdi", "Km 2 Gboko Road, opposite 2nd Gate, Benue State University", "",
     "Guest house near Benue State University."),
    ("Green Diamond Hotels Limited", "Hotel", "Mkar, Gboko", "Gboko", "26 Mkar University Road, Mkar, Gboko", "",
     "Hotel near Mkar, Gboko."),
    # Recreation
    ("City Bay Park", "Recreation", "Makurdi", "Makurdi", "", "",
     "Recreation centre with event hall, garden, swimming pool, picnic area, rooftop lounge and food spots."),
    ("Sese Park and Event Center", "Recreation", "High Level, Makurdi", "Makurdi", "Opposite International Market, Plot 10 Deeper Life Lane, Camp Road, High Level, Makurdi", "08126064008",
     "Green park for relaxation, family outings and events."),
    ("Balcony Garden Resort", "Recreation", "Makurdi", "Makurdi", "No. 2 George Akume Road, near Catholic Youth Centre, Makurdi", "07036201299",
     "Garden and entertainment spot known for evening shows."),
    ("Makurdi Club", "Recreation", "Old GRA, Makurdi", "Makurdi", "Asom Bur Street, Old GRA, Makurdi", "",
     "Social club founded in 1930, popular on weekends."),
    ("Makurdi Beach (River Benue banks)", "Recreation", "Near the new bridge, Makurdi", "Makurdi", "", "",
     "Sandy river banks for picnics, boat rides and sightseeing, best in the dry season. Be careful near deep water."),
    ("NAF Sports Complex and Swimming Pool", "Recreation", "NAF Base, Makurdi-Gboko Road", "Makurdi", "NAF Base, Makurdi-Gboko Road, Makurdi", "",
     "Swimming, tennis and golf. Confirm public access rules before you go."),
    ("Exodus Cinemas & Cafe", "Recreation", "Makurdi", "Makurdi", "", "", "Cinema and cafe in Makurdi."),
    ("McCarthy Stadium", "Recreation", "Makurdi", "Makurdi", "", "", "Sports stadium in Makurdi."),
    # Attractions
    ("Makurdi Zoological Garden", "Attraction", "Makurdi", "Makurdi", "Benue State University campus, Makurdi", "",
     "Zoo in the state capital. Confirm opening days and condition before you visit."),
    ("Dajo Pottery", "Attraction", "Makurdi-Gboko Road, Makurdi", "Makurdi", "Dajo Close, Makurdi-Gboko Road, Makurdi", "",
     "Privately owned pottery that sells handmade pots to visitors."),
    ("Makurdi Modern Market", "Attraction", "Makurdi", "Makurdi", "", "", "Main market for local goods and food."),
    ("Food Basket Statue", "Attraction", "Wurukum Roundabout, Makurdi", "Makurdi", "Wurukum Roundabout, Makurdi", "",
     "Statue celebrating Benue as the Food Basket of the Nation."),
    ("Tor Tiv Palace", "Attraction", "Gboko", "Gboko", "Gboko", "",
     "Historic palace of the Tor Tiv in Gboko. Ask permission before visiting."),
    ("Otukpo Golf Course", "Attraction", "Otukpo", "Otukpo", "Otukpo", "",
     "Golf course in Otukpo. Confirm access rules and fees."),
    ("Ikwe Wildlife Park", "Attraction", "Igbor (Makurdi-Aliade road)", "", "About 30 km from Makurdi on the Makurdi-Aliade road", "",
     "Wildlife park with a conference hall and chalets. Confirm status before you go."),
    ("Enemabia Warm Spring", "Attraction", "Orokam, Ogbadibo", "", "Orokam, Ogbadibo Local Government Area", "",
     "A natural warm spring. Confirm road access before you go."),
    ("Anwase-Abande Ranges", "Attraction", "Kwande", "", "Kwande Local Government Area", "",
     "Hill ranges. Go with a local guide."),
    # Food
    ("Dexters Restaurant", "Food", "Wurukum, Makurdi", "Makurdi", "Old Otukpo Road, Wurukum, Makurdi", "09036011289",
     "Known for jollof rice and chicken."),
    ("Madam Ruth Restaurant", "Food", "Makurdi", "Makurdi", "NPSC Makurdi Depot, Makurdi", "08169236189",
     "Nigerian and continental dishes. Dine in or takeaway."),
    ("Madam Dooyan Restaurant", "Food", "Otukpo Road, Makurdi", "Makurdi", "Otukpo Road, Makurdi", "07036702672", "Local restaurant."),
    ("Ark City Cafe and Grill", "Food", "Old GRA, Makurdi", "Makurdi", "3 Atoshi Close, Old GRA, Makurdi", "",
     "Cafe and grill with outdoor seating and a bar."),
    ("Star Shawarma", "Food", "Kashim Ibrahim Road, Makurdi", "Makurdi", "Kashim Ibrahim Road, Makurdi", "", "Shawarma and snacks."),
    ("Tito Yoghurt", "Food", "Railway Bye Pass, Makurdi", "Makurdi", "Railway Bye Pass, Kashim Ibrahim Road, Makurdi", "",
     "Known for fura de nono (millet and yoghurt drink)."),
    ("Fish World Bar and Grill", "Food", "Woodland Park area, Makurdi", "Makurdi", "Around Woodland Park, Makurdi", "", "Fish and grill spot."),
    ("Doo Restaurant", "Food", "Old GRA, Makurdi", "Makurdi", "Old GRA, Makurdi", "", "Restaurant in Old GRA."),
    ("Golden Plate Restaurant", "Food", "Makurdi", "Makurdi", "", "", "Restaurant in Makurdi."),
    ("Lady F Restaurant", "Food", "Gboko", "Gboko", "Makir Zakpe Way, Gboko", "", "Restaurant in Gboko."),
    ("Sena Restaurant", "Food", "Gboko", "Gboko", "Gboko Road, Gboko", "", "Restaurant in Gboko."),
]
OBSOLETE_SEEDS = ["Benue Hotels"]


def init_db():
    conn = get_conn()
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS places (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, category TEXT NOT NULL, area TEXT NOT NULL,
            price INTEGER, phone TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '', approved INTEGER NOT NULL DEFAULT 0)""")
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(places)")]
        if "town" not in cols:
            conn.execute("ALTER TABLE places ADD COLUMN town TEXT NOT NULL DEFAULT ''")
        if "image" not in cols:
            conn.execute("ALTER TABLE places ADD COLUMN image TEXT NOT NULL DEFAULT ''")
        if "address" not in cols:
            conn.execute("ALTER TABLE places ADD COLUMN address TEXT NOT NULL DEFAULT ''")
        if "menu_image" not in cols:
            conn.execute("ALTER TABLE places ADD COLUMN menu_image TEXT NOT NULL DEFAULT ''")
        conn.execute("""CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            place_id INTEGER NOT NULL, author TEXT NOT NULL,
            rating INTEGER NOT NULL, comment TEXT NOT NULL DEFAULT '')""")
        conn.execute("DELETE FROM places WHERE name LIKE 'SAMPLE - %'")  # remove old placeholders
        for old in OBSOLETE_SEEDS:
            conn.execute("DELETE FROM places WHERE name=?", (old,))
        for name, cat, area, town, addr, phone, desc in SEEDS:
            row = conn.execute("SELECT id, address FROM places WHERE name=?", (name,)).fetchone()
            if not row:
                conn.execute("INSERT INTO places (name, category, area, town, address, phone, description, approved) "
                             "VALUES (?,?,?,?,?,?,?,1)", (name, cat, area, town, addr, phone, desc))
            elif not row["address"] and addr:
                conn.execute("UPDATE places SET address=? WHERE id=?", (addr, row["id"]))
        conn.commit()
    finally:
        conn.close()


init_db()


# ---------- helpers ----------
def esc(value):
    return html.escape(str(value if value is not None else ""))


def clean(text, max_len):
    return " ".join((text or "").split())[:max_len]


def normalize_phone(raw):
    """Return an 11-digit Nigerian number like 08031234567, '' if blank, None if invalid."""
    digits = re.sub(r"[\s\-()]", "", raw or "")
    if not digits:
        return ""
    if digits.startswith("+234"):
        digits = "0" + digits[4:]
    elif digits.startswith("234") and len(digits) == 13:
        digits = "0" + digits[3:]
    return digits if re.fullmatch(r"0[789][01]\d{8}", digits) else None


def parse_price(raw):
    """Return int price, None if blank, False if invalid."""
    raw = (raw or "").strip().replace(",", "")
    if not raw:
        return None
    if not raw.isdigit() or int(raw) > 10_000_000:
        return False
    return int(raw)


def km_between(a, b):
    """Straight-line distance in km between two towns in TOWNS (haversine formula)."""
    (la1, lo1), (la2, lo2) = TOWNS[a], TOWNS[b]
    p1, p2 = math.radians(la1), math.radians(la2)
    dphi, dlam = p2 - p1, math.radians(lo2 - lo1)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlam / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def drive_estimate(a, b):
    """Return (straight_km, road_km, hours). Road = straight x 1.3, speed 50 km/h. Estimates only."""
    straight = km_between(a, b)
    road = straight * 1.3
    return round(straight), round(road), road / 50


def fmt_hours(h):
    mins = int(round(h * 60 / 5) * 5)
    return f"{mins // 60}h {mins % 60:02d}min" if mins >= 60 else f"{mins} min"


def image_type(data):
    """Return file extension if data looks like jpg/png/webp, else None."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def read_image(upload, label, errors):
    """Validate an uploaded image. Returns (new_file_name, bytes), or ('', b'') with a message in errors."""
    if upload is None or not upload.filename:
        return "", b""
    data = upload.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        errors.append(f"{label} is too large (max 2 MB).")
        return "", b""
    ext = image_type(data)
    if ext is None:
        errors.append(f"{label} must be a real jpg, png or webp image.")
        return "", b""
    return f"{uuid.uuid4().hex}.{ext}", data


CSS = """
:root{--ink:#0f172a;--bg:#f8fafc}
*{box-sizing:border-box}
body{font-family:system-ui,"Segoe UI",Arial,sans-serif;margin:0;background:var(--bg);color:var(--ink);line-height:1.55}
header{position:sticky;top:0;z-index:20;background:linear-gradient(90deg,#14532d,#0f766e);padding:10px 16px;display:flex;
flex-wrap:wrap;align-items:center;gap:4px 10px;box-shadow:0 2px 10px #0004}
header a{color:#fff;text-decoration:none;font-weight:600;font-size:.92em;padding:5px 8px;border-radius:8px}
header a:hover{background:#ffffff2e}header a.logo{font-size:1.25em;color:#fde68a;margin-right:auto}
main{max-width:1040px;margin:auto;padding:16px}
h1,h2,h3{line-height:1.25}
a{color:#0f766e}
.card{background:#fff;border-radius:14px;padding:14px;margin:12px 0;box-shadow:0 2px 10px #0f172a14;overflow:hidden;transition:.2s}
.card.big{padding:0}.card.big .body{padding:16px}
.c-Hotel{--c:#2563eb}.c-Food{--c:#ea580c}.c-Attraction{--c:#16a34a}.c-Recreation{--c:#0d9488}.c-Event{--c:#9333ea}
.card[class*='c-']{border-top:4px solid var(--c)}
.tag{background:var(--c,#f59e0b);color:#fff;border-radius:20px;padding:2px 12px;font-size:.78em;font-weight:700}
.btn{display:inline-block;background:linear-gradient(135deg,#14532d,#0f766e);color:#fff;padding:9px 16px;border-radius:10px;
text-decoration:none;border:0;cursor:pointer;margin:6px 6px 0 0;font-weight:600}
.btn:hover{filter:brightness(1.12)}.wa{background:linear-gradient(135deg,#16a34a,#25d366)}
.err{background:#fee2e2;color:#991b1b;padding:10px 14px;border-radius:10px;margin:10px 0}
.ok{background:#dcfce7;color:#14532d;padding:10px 14px;border-radius:10px;margin:10px 0}
input,select,textarea{padding:10px;margin:4px 0;width:100%;border:1px solid #cbd5e1;border-radius:10px;font:inherit;background:#fff}
.row{display:flex;gap:8px;flex-wrap:wrap}.row>*{flex:1;min-width:130px}
.hero{position:relative;height:400px;overflow:hidden;border-radius:18px;background:linear-gradient(135deg,#14532d,#f59e0b)}
.slide{position:absolute;inset:0;background-size:cover;background-position:center;opacity:0;animation:fade 24s infinite}
.slide:nth-child(2){animation-delay:6s}.slide:nth-child(3){animation-delay:12s}.slide:nth-child(4){animation-delay:18s}
@keyframes fade{0%{opacity:0}5%{opacity:1}25%{opacity:1}30%{opacity:0}100%{opacity:0}}
.hero-text{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;padding:28px 28px 70px;
color:#fff;background:linear-gradient(90deg,#000b,#0001)}
.hero-text h1{font-size:2.7em;margin:0 0 8px;text-shadow:0 2px 8px #0008}
.hero-text p{font-size:1.15em;max-width:560px;margin:0 0 12px}
.hero-text .btn{align-self:flex-start;background:#f59e0b;color:#1c1917}
.search{margin-top:-46px;position:relative;z-index:2;padding:16px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:18px 0}
.tile{background:var(--c,#0f766e);border-radius:14px;padding:16px 8px;text-align:center;text-decoration:none;color:#fff;
font-weight:700;box-shadow:0 3px 10px #0f172a26;transition:.2s}.tile:hover{transform:translateY(-3px)}
.tile span{display:block;font-size:2.1em}
.sec{display:flex;justify-content:space-between;align-items:baseline;margin-top:26px}.sec h2{margin:0}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px}
.grid .card{margin:0;padding:0}.grid .card:hover{transform:translateY(-4px);box-shadow:0 10px 24px #0f172a2e}
.grid .body{padding:12px 14px 14px}.grid h3{margin:8px 0 4px}.grid p{margin:4px 0;color:#475569;font-size:.92em}
.thumb{width:100%;height:190px;object-fit:cover;display:block}
.why{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:26px 0}
.why div{background:#fff;border-radius:14px;padding:16px;box-shadow:0 2px 10px #0f172a14;border-left:5px solid #f59e0b}
.chips a{display:inline-block;background:#ffedd5;color:#9a3412;border-radius:20px;padding:5px 14px;margin:3px;
text-decoration:none;font-weight:600;font-size:.9em}.chips a:hover{background:#fdba74}
table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #e2e8f0;padding:9px;text-align:left}
th{background:#f1f5f9}
footer{margin-top:30px;padding:22px 16px;text-align:center;background:#0f172a;color:#cbd5e1;font-size:.9em}
@media(max-width:600px){.hero{height:340px}.hero-text h1{font-size:1.9em}}
"""


def page(title, body, status=200):
    doc = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{esc(title)} - Makurdi Explorer</title><style>{CSS}</style></head><body>"
        "<header><a class='logo' href='/'>&#127796; Makurdi Explorer</a><a href='/category/hotels'>Hotels</a>"
        "<a href='/category/food'>Food</a><a href='/category/attractions'>Attractions</a>"
        "<a href='/category/recreation'>Recreation</a><a href='/category/events'>Events</a><a href='/distance'>Distances</a>"
        "<a href='/culture'>Culture</a><a href='/add'>Add a place</a></header><main>" + body + "</main>"
        "<footer>Makurdi Explorer - Tourism and hospitality in Benue State.<br>Details come from public listings. "
        "Please confirm prices, phone numbers and opening times before you visit.</footer></body></html>"
    )
    return HTMLResponse(doc, status_code=status)


def stars(avg):
    return "No reviews yet" if avg is None else f"{avg} / 5"


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def find_photo(folder, r):
    """Look for static/<folder>/<place-slug>.<ext> or <place-id>.<ext>. Return its URL or ''."""
    for key in (slugify(r["name"]), str(r["id"])):
        for ext in ("jpg", "jpeg", "png", "webp"):
            if os.path.exists(os.path.join("static", folder, f"{key}.{ext}")):
                return f"/static/{folder}/{key}.{ext}"
    return ""


def thumb(r):
    """Picture priority: uploaded photo, then static/places/<slug or id>, then a category illustration."""
    if r["image"]:
        src = f"/uploads/{esc(r['image'])}"
    else:
        src = find_photo("places", r) or f"/static/images/{r['category'].lower()}.svg"
    return f"<img class='thumb' loading='lazy' src='{src}' alt='{esc(r['name'])}'>"


def card(r):
    price = "Free" if r["price"] == 0 else (f"N{r['price']:,}" if r["price"] else "Price not listed")
    return (
        f"<div class='card c-{esc(r['category'])}'>{thumb(r)}<div class='body'><span class='tag'>{esc(r['category'])}</span> "
        f"<h3><a href='/place/{r['id']}'>{esc(r['name'])}</a></h3>"
        f"<p>{esc(r['address'] or r['area'])}<br>{esc(price)} | {esc(stars(r['avg']))}</p></div></div>"
    )


SELECT_PLACES = ("SELECT p.*, (SELECT ROUND(AVG(rating),1) FROM reviews WHERE place_id=p.id) AS avg "
                 "FROM places p WHERE approved=1")


# ---------- error handling ----------
@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return page("Not found", "<h2>Page not found</h2><p>We could not find that page.</p>"
                    "<a class='btn' href='/'>Back to home</a>", 404)
    return page("Error", f"<div class='err'>Something went wrong ({exc.status_code}).</div>", exc.status_code)


@app.exception_handler(sqlite3.Error)
async def db_error(request: Request, exc: sqlite3.Error):
    return page("Try again", "<div class='err'>The database is busy or unavailable. "
                "Please try again in a moment.</div>", 503)


# ---------- public pages ----------
def hero():
    slides = "".join(f"<div class='slide' style=\"background-image:url('/static/images/hero{i}.jpg'),url('/static/images/hero{i}.svg')\"></div>"
                     for i in range(1, 5))
    return (f"<div class='hero'>{slides}<div class='hero-text'><h1>Discover Benue State</h1>"
            "<p>Find hotels, great food, parks, rivers and attractions. Start in Makurdi, the Food Basket city.</p>"
            "<a class='btn' href='/category/hotels'>Find a place to stay</a></div></div>")


def find_places(q="", category="", area="", max_price=""):
    q, area = clean(q, 60), clean(area, 40)
    sql, params, note = SELECT_PLACES, [], ""
    if q:
        sql += " AND (name LIKE ? OR description LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    if category in CATEGORIES:
        sql += " AND category=?"
        params.append(category)
    if area:
        sql += " AND area LIKE ?"
        params.append(f"%{area}%")
    if max_price.strip():
        mp = parse_price(max_price)
        if mp is None or mp is False:
            note = "<div class='err'>Max price must be a number. That filter was ignored.</div>"
        else:
            sql += " AND price IS NOT NULL AND price<=?"
            params.append(mp)
    conn = get_conn()
    try:
        rows = conn.execute(sql + " ORDER BY name", params).fetchall()
    finally:
        conn.close()
    return rows, note, q, area


@app.get("/", response_class=HTMLResponse)
def home(q: str = "", category: str = "", area: str = "", max_price: str = ""):
    searching = any(x.strip() for x in (q, category, area, max_price))
    rows, note, q, area = find_places(q, category, area, max_price)
    opts = "<option value=''>All categories</option>" + "".join(
        f"<option value='{c}'{' selected' if c == category else ''}>{PLURAL[c]}</option>" for c in CATEGORIES)
    tiles = "".join(f"<a class='tile c-{c}' href='/category/{sl}'><span>{ICONS[c]}</span>{PLURAL[c]}</a>"
                    for sl, c in SLUGS.items()) + \
        "<a class='tile' style='--c:#475569' href='/distance'><span>&#128663;</span>Distances</a>"
    form = (f"<form class='card search'><div class='row'><input name='q' placeholder='Search hotels, food, parks...' value='{esc(q)}'>"
            f"<select name='category'>{opts}</select><input name='area' placeholder='Area' value='{esc(area)}'>"
            f"<input name='max_price' placeholder='Max price (N)' value='{esc(max_price)}'></div>"
            "<button class='btn'>Search</button></form>")
    body = hero() + form + note + f"<div class='tiles'>{tiles}</div>"
    if searching:
        body += ("<div class='grid'>" + "".join(card(r) for r in rows) + "</div>") if rows else \
            "<div class='card'>No places found. Try a different search.</div>"
    else:
        for sl, c in SLUGS.items():
            picks, _, _, _ = find_places(category=c)
            if not picks:
                continue
            body += (f"<div class='sec'><h2>{ICONS[c]} {PLURAL[c]}</h2><a href='/category/{sl}'>See all</a></div>"
                     "<div class='grid' style='margin-top:12px'>" + "".join(card(r) for r in picks[:3]) + "</div>")
        body += ("<div class='why'><div><b>Real addresses</b><br>Find places fast, with a Google Maps link.</div>"
                 "<div><b>Call or WhatsApp</b><br>Contact a place directly from its page.</div>"
                 "<div><b>Honest reviews</b><br>Visitors rate places from 1 to 5.</div>"
                 "<div><b>Distances</b><br>Estimate drive time between Benue towns.</div></div>")
    return page("Home", body)


DISHES = ["Pounded yam", "Yam porridge", "Jollof rice", "Egusi soup", "Pepper soup",
          "Suya", "Moi moi", "Fresh river fish", "Soybean snacks"]


@app.get("/category/{slug}", response_class=HTMLResponse)
def category_page(slug: str, area: str = "", q: str = ""):
    cat = SLUGS.get(slug.lower())
    if not cat:
        raise StarletteHTTPException(404)
    rows, _, q, area = find_places(q=q, category=cat, area=area)
    conn = get_conn()
    try:
        all_rows = conn.execute("SELECT id, name, area FROM places WHERE approved=1 AND category=? ORDER BY name",
                                (cat,)).fetchall()
    finally:
        conn.close()
    areas = sorted({r["area"] for r in all_rows})
    jump = (f"<option value=''>Select a {cat.lower()}...</option>" +
            "".join(f"<option value='/place/{r['id']}'>{esc(r['name'])} - {esc(r['area'])}</option>"
                    for r in all_rows))
    area_opts = "<option value=''>All locations</option>" + "".join(
        f"<option{' selected' if a == area else ''}>{esc(a)}</option>" for a in areas)
    body = (f"<h1>{ICONS[cat]} {PLURAL[cat]} in Benue</h1>"
            f"<div class='card c-{cat}'><div class='body'><label>Jump to a {cat.lower()}</label>"
            f"<select onchange=\"if(this.value)location=this.value\">{jump}</select>"
            f"<form><label>Filter by location</label><select name='area' onchange='this.form.submit()'>{area_opts}</select>"
            "</form></div></div>")
    if cat == "Food":
        body += ("<h3>Popular dishes (tap to search)</h3><div class='chips'>" +
                 "".join(f"<a href='/category/food?q={esc(d)}'>{esc(d)}</a>" for d in DISHES) +
                 "</div><p><small>Common dishes across Benue and Nigeria. Add the local specialities you verify.</small></p>")
    body += ("<div class='grid'>" + "".join(card(r) for r in rows) + "</div>") if rows else \
        f"<div class='card'><div class='body'>Nothing listed under {PLURAL[cat].lower()} yet. <a href='/add'>Add one</a>.</div></div>"
    if cat == "Attraction":
        lines = []
        for r in rows:
            if r["town"] in TOWNS and r["town"] != "Makurdi":
                _, road, hrs = drive_estimate("Makurdi", r["town"])
                dist = f"about {road} km, {fmt_hours(hrs)}"
            elif r["town"] == "Makurdi":
                dist = "In Makurdi"
            else:
                dist = "Check Google Maps"
            lines.append(f"<tr><td>{esc(r['name'])}</td><td>{esc(r['area'])}</td><td>{esc(dist)}</td></tr>")
        body += ("<h3>Distance from Makurdi (estimate)</h3><div class='card'><div class='body' style='overflow-x:auto'>"
                 "<table><tr><th>Site</th><th>Location</th><th>Drive</th></tr>" + "".join(lines) +
                 "</table></div></div>")
    return page(PLURAL[cat], body)


@app.get("/distance", response_class=HTMLResponse)
def distance(a: str = "", b: str = ""):
    names = list(TOWNS)

    def sel(name, val):
        return (f"<select name='{name}'><option value=''>Choose a town</option>" +
                "".join(f"<option{' selected' if n == val else ''}>{n}</option>" for n in names) + "</select>")

    result = ""
    if a or b:
        if a not in TOWNS or b not in TOWNS:
            result = "<div class='err'>Please choose two towns from the lists.</div>"
        elif a == b:
            result = "<div class='err'>Choose two different towns.</div>"
        else:
            straight, road, hrs = drive_estimate(a, b)
            result = (f"<div class='ok'><b>{esc(a)} to {esc(b)}</b><br>Straight line: about {straight} km<br>"
                      f"By road: about {road} km<br>Drive time: about {fmt_hours(hrs)}</div>")
    rows = "".join(
        f"<tr><td>{n}</td><td>{drive_estimate('Makurdi', n)[1]} km</td><td>{fmt_hours(drive_estimate('Makurdi', n)[2])}</td></tr>"
        for n in names if n != "Makurdi")
    body = ("<h2>Distance and drive time</h2><form class='card'><div class='row'>" + sel("a", a) + sel("b", b) +
            "</div><button class='btn'>Calculate</button></form>" + result +
            "<h3>From Makurdi</h3><div class='card'><table><tr><th>Town</th><th>Road</th><th>Drive</th></tr>" + rows +
            "</table></div><p><small>Estimates: road distance is straight-line x 1.3 and speed is 50 km/h. "
            "Road conditions, traffic and checkpoints change the real time. Confirm with Google Maps.</small></p>")
    return page("Distances", body)


def render_place(pid, msg="", status=200):
    if not str(pid).isdigit():
        raise StarletteHTTPException(404)
    conn = get_conn()
    try:
        p = conn.execute(SELECT_PLACES + " AND id=?", (int(pid),)).fetchone()
        if not p:
            raise StarletteHTTPException(404)
        revs = conn.execute("SELECT * FROM reviews WHERE place_id=? ORDER BY id DESC", (p["id"],)).fetchall()
    finally:
        conn.close()
    contact = ""
    if p["phone"]:
        contact = (f"<a class='btn' href='tel:{esc(p['phone'])}'>Call</a>"
                   f"<a class='btn wa' href='https://wa.me/234{esc(p['phone'][1:])}'>WhatsApp</a>")
    addr = ""
    if p["address"]:
        q = urllib.parse.quote_plus(f"{p['name']} {p['address']} Benue Nigeria")
        addr = (f"<p><b>Address:</b> {esc(p['address'])} "
                f"<a href='https://www.google.com/maps/search/?api=1&query={q}' target='_blank' rel='noopener'>Open in Google Maps</a></p>")
    menu = ""
    if p["menu_image"]:
        menu_src = f"/uploads/{esc(p['menu_image'])}"
    else:
        menu_src = find_photo("menus", p)
    if menu_src:
        menu = f"<h3>Menu / price list</h3><img class='thumb' style='height:auto' src='{menu_src}' alt='Menu for {esc(p['name'])}'>"
    far = ""
    if p["town"] in TOWNS and p["town"] != "Makurdi":
        _, road, hrs = drive_estimate("Makurdi", p["town"])
        far = f"<p>From Makurdi: about {road} km, {fmt_hours(hrs)} by road (estimate).</p>"
    body = (msg + f"<div class='card big c-{esc(p['category'])}'>{thumb(p)}<div class='body'><span class='tag'>{esc(p['category'])}</span>"
            f"<h2>{esc(p['name'])}</h2><p>{esc(p['area'])} | {esc(stars(p['avg']))}</p>{addr}{far}"
            f"<p>{esc(p['description']) or 'No description yet.'}</p>{contact}{menu}</div></div><h3>Reviews</h3>")
    body += "".join(f"<div class='card'><b>{esc(r['author'])}</b> - {r['rating']}/5<br>{esc(r['comment'])}</div>"
                    for r in revs) or "<p>Be the first to review.</p>"
    body += (f"<form class='card' method='post' action='/place/{p['id']}/review'><h3>Add a review</h3>"
             "<input name='author' placeholder='Your name (optional)' maxlength='40'>"
             "<input name='rating' placeholder='Rating 1-5' required>"
             "<textarea name='comment' placeholder='Comment' maxlength='500'></textarea>"
             "<button class='btn'>Submit</button></form>")
    return page(p["name"], body, status)


@app.get("/place/{pid}", response_class=HTMLResponse)
def place(pid: str):
    return render_place(pid)


@app.post("/place/{pid}/review", response_class=HTMLResponse)
def add_review(pid: str, author: str = Form(""), rating: str = Form(""), comment: str = Form("")):
    if not pid.isdigit():
        raise StarletteHTTPException(404)
    author = clean(author, 40) or "Anonymous"
    comment = clean(comment, 500)
    if not rating.strip().isdigit() or not 1 <= int(rating) <= 5:
        return render_place(pid, "<div class='err'>Rating must be a whole number from 1 to 5.</div>", 400)
    conn = get_conn()
    try:
        if not conn.execute("SELECT 1 FROM places WHERE id=? AND approved=1", (int(pid),)).fetchone():
            raise StarletteHTTPException(404)
        if conn.execute("SELECT 1 FROM reviews WHERE place_id=? AND author=? AND comment=?",
                        (int(pid), author, comment)).fetchone():
            return render_place(pid, "<div class='err'>That review was already submitted.</div>", 400)
        conn.execute("INSERT INTO reviews (place_id, author, rating, comment) VALUES (?,?,?,?)",
                     (int(pid), author, int(rating), comment))
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse(f"/place/{int(pid)}", status_code=303)


# ---------- business submission ----------
def add_form(msg="", v=None, status=200):
    v = v or {}
    opts = "".join(f"<option{' selected' if c == v.get('category') else ''}>{c}</option>" for c in CATEGORIES)
    body = (msg + "<h2>Add your place</h2><p>New listings are reviewed before they appear.</p>"
            "<form class='card' method='post' action='/add' enctype='multipart/form-data'>"
            f"<input name='name' placeholder='Name' maxlength='80' required value='{esc(v.get('name'))}'>"
            f"<select name='category'>{opts}</select>"
            f"<input name='area' placeholder='Area (e.g. Wurukum)' maxlength='40' required value='{esc(v.get('area'))}'>"
            f"<input name='address' placeholder='Street address (e.g. 12 Old Otukpo Road)' maxlength='120' value='{esc(v.get('address'))}'>"
            f"<input name='price' placeholder='Price in Naira (optional)' value='{esc(v.get('price'))}'>"
            "<select name='town'><option value=''>Nearest big town (optional)</option>" +
            "".join(f"<option{' selected' if t == v.get('town') else ''}>{t}</option>" for t in TOWNS) + "</select>"
            f"<input name='phone' placeholder='Phone e.g. 08031234567' value='{esc(v.get('phone'))}'>"
            "<label>Photo (jpg, png or webp, max 2 MB, optional)</label>"
            "<input type='file' name='photo' accept='image/jpeg,image/png,image/webp'>"
            "<label>Menu or price list photo (optional, max 2 MB)</label>"
            "<input type='file' name='menu' accept='image/jpeg,image/png,image/webp'>"
            f"<textarea name='description' placeholder='Description' maxlength='600'>{esc(v.get('description'))}</textarea>"
            "<button class='btn'>Submit for review</button></form>")
    return page("Add a place", body, status)


@app.get("/add", response_class=HTMLResponse)
def add_page():
    return add_form()


@app.post("/add", response_class=HTMLResponse)
def add_place(name: str = Form(""), category: str = Form(""), area: str = Form(""),
              price: str = Form(""), phone: str = Form(""), description: str = Form(""),
              town: str = Form(""), address: str = Form(""), photo: UploadFile = File(None),
              menu: UploadFile = File(None)):
    v = {"name": name, "category": category, "area": area, "price": price,
         "phone": phone, "description": description, "town": town, "address": address}
    name, area, description = clean(name, 80), clean(area, 40), clean(description, 600)
    errors = []
    if len(name) < 3:
        errors.append("Name must be at least 3 characters.")
    if category not in CATEGORIES:
        errors.append("Please choose a valid category.")
    if len(area) < 2:
        errors.append("Please enter the area.")
    p = parse_price(price)
    if p is False:
        errors.append("Price must be a whole number in Naira.")
    ph = normalize_phone(phone)
    if ph is None:
        errors.append("Phone number is not a valid Nigerian number.")
    if town and town not in TOWNS:
        errors.append("Please choose a town from the list.")
    address = clean(address, 120)
    image_name, image_data = read_image(photo, "Photo", errors)
    menu_name, menu_data = read_image(menu, "Menu photo", errors)
    if errors:
        return add_form("<div class='err'>" + "<br>".join(errors) + "</div>", v, 400)
    conn = get_conn()
    try:
        if conn.execute("SELECT 1 FROM places WHERE lower(name)=lower(?) AND lower(area)=lower(?)",
                        (name, area)).fetchone():
            return add_form("<div class='err'>This place was already submitted.</div>", v, 400)
        conn.execute("INSERT INTO places (name, category, area, town, address, price, phone, description, image, "
                     "menu_image, approved) VALUES (?,?,?,?,?,?,?,?,?,?,0)",
                     (name, category, area, town, address, p, ph, description, image_name, menu_name))
        conn.commit()
        for fname, fdata in ((image_name, image_data), (menu_name, menu_data)):
            if fname:
                with open(os.path.join(UPLOAD_DIR, fname), "wb") as f:
                    f.write(fdata)
    finally:
        conn.close()
    return page("Thank you", "<div class='ok'>Thank you! Your place will appear after review.</div>"
                "<a class='btn' href='/'>Back to home</a>")


# ---------- admin ----------
@app.get("/admin", response_class=HTMLResponse)
def admin(key: str = ""):
    if key != ADMIN_KEY:
        return page("Admin", "<div class='err'>Access denied.</div>", 403)
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM places WHERE approved=0 ORDER BY id").fetchall()
    finally:
        conn.close()
    body = "<h2>Pending places</h2>" + ("".join(
        f"<div class='card'><b>{esc(r['name'])}</b> ({esc(r['category'])}, {esc(r['area'])})"
        f"<form method='post' action='/admin/approve/{r['id']}'><input type='hidden' name='key' value='{esc(key)}'>"
        "<button class='btn'>Approve</button></form></div>" for r in rows) or "<p>Nothing pending.</p>")
    return page("Admin", body)


@app.post("/admin/approve/{pid}", response_class=HTMLResponse)
def approve(pid: str, key: str = Form("")):
    if key != ADMIN_KEY:
        return page("Admin", "<div class='err'>Access denied.</div>", 403)
    if not pid.isdigit():
        raise StarletteHTTPException(404)
    conn = get_conn()
    try:
        conn.execute("UPDATE places SET approved=1 WHERE id=?", (int(pid),))
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse(f"/admin?key={key}", status_code=303)


@app.get("/admin/photos", response_class=HTMLResponse)
def admin_photos(key: str = ""):
    if key != ADMIN_KEY:
        return page("Admin", "<div class='err'>Access denied.</div>", 403)
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM places WHERE approved=1 ORDER BY category, name").fetchall()
    finally:
        conn.close()
    have = sum(1 for r in rows if r["image"] or find_photo("places", r))
    trs = "".join(
        f"<tr><td>{'&#9989;' if (r['image'] or find_photo('places', r)) else '&#10060;'}</td><td>{esc(r['name'])}</td>"
        f"<td>static/places/{slugify(r['name'])}.jpg</td></tr>" for r in rows)
    return page("Photo checklist", f"<h2>Photo checklist</h2><p>{have} of {len(rows)} places have a photo. "
                "Save each photo with the file name shown.</p><div class='card' style='overflow-x:auto'>"
                f"<table><tr><th></th><th>Place</th><th>File name</th></tr>{trs}</table></div>")


@app.get("/culture", response_class=HTMLResponse)
def culture():
    return page("Culture corner",
                "<h2>Culture corner</h2><div class='card'><div class='body'>"
                "<p>Benue State is called the Food Basket of the Nation. Its people include the Tiv, Idoma, Igede "
                "and other communities. Each has its own food, festivals, music and dance.</p>"
                "<p><i>Add verified festivals, dances and dishes from all of Benue's communities here "
                "before you submit.</i></p></div></div>")
