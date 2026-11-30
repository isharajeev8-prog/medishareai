"""AI-Powered Medical Equipment Rental and Donation System - FastAPI backend.

Run:   uvicorn main:app --reload      then open  http://127.0.0.1:8000

Account types (each one gets its own dashboard page)
  donor     gives equipment away for free        -> /donor
  renter    rents equipment at a daily price     -> /renter
  receiver  receives donated equipment for free  -> /receiver
  admin     approves listings and requests       -> /admin
"""
import os
import re
import secrets
import time
import uuid
from datetime import date

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from assistant import answer, load_model, model_status
from database import (BASE_DIR, CATEGORIES, connect, hash_password, init_db,
                      verify_password)
from images import category_svg, kind_for, kind_svg, role_svg

STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(STATIC_DIR, "uploads")
COOKIE = "medishare_token"
SESSION_DAYS = 7
MAX_UPLOAD = 4 * 1024 * 1024  # 4 MB
CATEGORY_LABEL = dict(CATEGORIES)
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9]{10}$")                  # exactly 10 digits: no letters, no spaces, not shorter or longer
class _NameRe:
    """Name = letters (any language), spaces, dot, apostrophe, hyphen. No digits or other symbols."""
    @staticmethod
    def match(name):
        import unicodedata
        return bool(name) and name[0].isalpha() and all(
            unicodedata.category(c)[0] in "LM" or c in " .'-" for c in name)


NAME_RE = _NameRe()


def check_password(pw):
    if len(pw) < 8:
        fail(400, "Password must be at least 8 characters.")
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"[0-9]", pw):
        fail(400, "Password must contain at least one letter and one number.")

ROLES = {
    "donor": {"label": "Donor", "page": "/donor"},
    "renter": {"label": "Renter", "page": "/renter"},
    "receiver": {"label": "Receiver", "page": "/receiver"},
    "admin": {"label": "Admin", "page": "/admin"},
}
SIGNUP_ROLES = ("donor", "renter", "receiver")

app = FastAPI(title="CareLoop - Medical Equipment Rental & Donation System")
os.makedirs(UPLOAD_DIR, exist_ok=True)
init_db()
load_model()   # loads model/symptom_model.pkl for the AI assistant (retrains it if missing)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# =========================================================================== pages
# One HTML file per page, exactly like crop.html / login.html / signup.html.
PAGES = {
    "/": "index.html",
    "/login": "login.html",
    "/signup": "signup.html",
    "/forgot": "forgot.html",
    "/equipment": "equipment.html",
    "/item": "item.html",
    "/donate": "donate.html",
    "/donor": "donor.html",
    "/renter": "renter.html",
    "/receiver": "receiver.html",
    "/admin": "admin.html",
}


def _page(filename):
    path = os.path.join(BASE_DIR, filename)

    def page():
        return FileResponse(path, media_type="text/html", headers={"Cache-Control": "no-store"})   # always show the newest page
    return page


for _route, _file in PAGES.items():
    app.get(_route, include_in_schema=False)(_page(_file))


# =========================================================================== pictures
_SVG = {"Cache-Control": "public, max-age=3600"}


@app.get("/img/kind/{kind}", include_in_schema=False)
def img_kind(kind: str):
    return Response(kind_svg(kind), media_type="image/svg+xml", headers=_SVG)


@app.get("/img/category/{slug}", include_in_schema=False)
def img_category(slug: str):
    return Response(category_svg(slug), media_type="image/svg+xml", headers=_SVG)


@app.get("/img/role/{role}", include_in_schema=False)
def img_role(role: str):
    return Response(role_svg(role), media_type="image/svg+xml", headers=_SVG)


# =========================================================================== helpers
def fail(status, message):
    raise HTTPException(status_code=status, detail=message)


def current_user(conn, request):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    return conn.execute(
        """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token = ? AND s.created_at >= datetime('now', ?)""",
        (token, f"-{SESSION_DAYS} days")).fetchone()


def require_user(conn, request, *roles):
    user = current_user(conn, request)
    if user is None:
        fail(401, "Please log in to continue.")
    if roles and user["role"] not in roles:
        fail(403, "This page belongs to a different account type.")
    return user


def user_public(user):
    return {"id": user["id"], "name": user["name"], "email": user["email"], "phone": user["phone"],
            "role": user["role"], "role_label": ROLES[user["role"]]["label"],
            "dashboard": ROLES[user["role"]]["page"]}


def price_label(row):
    if row["listing_type"] == "donate":
        return "Free"
    p = row["price_per_day"]
    return "₹{:,.0f} / day".format(p) if p == int(p) else "₹{:,.2f} / day".format(p)


def image_url(row):
    if row["image"]:
        return "/static/uploads/" + row["image"]
    return "/img/kind/" + kind_for(row["name"], row["category"])


def equip_dict(row):
    keys = row.keys()
    d = {k: row[k] for k in ("id", "name", "category", "description", "condition", "address", "city",
                              "price_per_day", "listing_type", "status", "created_at")}
    d["category_label"] = CATEGORY_LABEL.get(row["category"], "Equipment")
    d["image"] = image_url(row)
    d["price_label"] = price_label(row)
    for extra in ("owner_name", "waiting"):
        if extra in keys:
            d[extra] = row[extra]
    return d


def start_session(conn, user_id):
    conn.execute("DELETE FROM sessions WHERE created_at < datetime('now', ?)", (f"-{SESSION_DAYS} days",))
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, user_id))
    conn.commit()
    return token


def session_response(payload, token):
    resp = JSONResponse(payload)
    resp.set_cookie(COOKIE, token, httponly=True, samesite="lax", path="/",
                    max_age=SESSION_DAYS * 86400)
    return resp


# =========================================================================== request bodies
# Every field has a default so missing values give a friendly message (not a raw 422).
class SignupIn(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    password: str = ""
    confirm: str = ""
    account_type: str = ""


class LoginIn(BaseModel):
    email: str = ""
    password: str = ""


class ForgotIn(BaseModel):
    email: str = ""
    phone: str = ""
    password: str = ""
    confirm: str = ""


class RequestIn(BaseModel):
    start_date: str = ""
    end_date: str = ""
    note: str = ""


class AssistantIn(BaseModel):
    message: str = ""


# =========================================================================== public data
@app.get("/api/meta")
def api_meta():
    with connect() as conn:
        cities = [r[0] for r in conn.execute(
            "SELECT DISTINCT city FROM equipment WHERE status='available' ORDER BY city")]
    return {"categories": [{"slug": s, "label": l} for s, l in CATEGORIES], "cities": cities}


@app.get("/api/stats")
def api_stats():
    with connect() as conn:
        one = lambda sql: conn.execute(sql).fetchone()[0]
        stats = {
            "available": one("SELECT COUNT(*) FROM equipment WHERE status='available'"),
            "donated": one("SELECT COUNT(*) FROM requests WHERE kind='donate' AND status='approved'"),
            "rentals": one("SELECT COUNT(*) FROM requests WHERE kind='rent' AND status IN ('approved','returned')"),
            "members": one("SELECT COUNT(*) FROM users WHERE role != 'admin'"),
        }
        featured = [equip_dict(r) for r in conn.execute(
            "SELECT * FROM equipment WHERE status='available' ORDER BY created_at DESC, id DESC LIMIT 6")]
        counts = {r["category"]: r["n"] for r in conn.execute(
            "SELECT category, COUNT(*) n FROM equipment WHERE status='available' GROUP BY category")}
    return {"stats": stats, "featured": featured, "counts": counts}


@app.get("/api/equipment")
def api_equipment_list(request: Request):
    qp = request.query_params
    q = qp.get("q", "").strip()
    category, ltype, city = qp.get("category", ""), qp.get("type", ""), qp.get("city", "")
    sort = qp.get("sort", "newest")
    sql = "SELECT * FROM equipment WHERE status = 'available'"
    params = []
    if q:
        sql += " AND (name LIKE ? OR description LIKE ? OR city LIKE ? OR address LIKE ?)"
        params += [f"%{q}%"] * 4
    if category in CATEGORY_LABEL:
        sql += " AND category = ?"
        params.append(category)
    if ltype in ("rent", "donate"):
        sql += " AND listing_type = ?"
        params.append(ltype)
    if city:
        sql += " AND city = ?"
        params.append(city)
    order = {"price_low": "price_per_day ASC, id DESC", "price_high": "price_per_day DESC, id DESC"}
    sql += " ORDER BY " + order.get(sort, "created_at DESC, id DESC")
    with connect() as conn:
        return {"items": [equip_dict(r) for r in conn.execute(sql, params)]}


@app.get("/api/equipment/{item_id}")
def api_equipment_detail(item_id: int, request: Request):
    with connect() as conn:
        item = conn.execute(
            """SELECT e.*, u.name AS owner_name FROM equipment e
               JOIN users u ON u.id = e.owner_id WHERE e.id = ?""", (item_id,)).fetchone()
        if item is None:
            fail(404, "We could not find that equipment.")
        user = current_user(conn, request)
        is_owner = user is not None and user["id"] == item["owner_id"]
        is_admin = user is not None and user["role"] == "admin"
        if item["status"] != "available" and not (is_owner or is_admin):
            fail(404, "We could not find that equipment.")
        pending = False
        if user is not None:
            pending = conn.execute(
                "SELECT 1 FROM requests WHERE equipment_id=? AND user_id=? AND status='pending'",
                (item_id, user["id"])).fetchone() is not None
        data = equip_dict(item)
        data["owner_name"] = item["owner_name"].split()[0]  # first name only
        data["is_owner"] = is_owner
        data["my_pending"] = pending
        return data


# =========================================================================== accounts
@app.get("/api/me")
def api_me(request: Request):
    with connect() as conn:
        user = current_user(conn, request)
        late = overdue_count(conn, user["id"]) if user and user["role"] == "renter" else 0
        return {"user": user_public(user) if user else None, "overdue_count": late}


@app.post("/api/signup")
def api_signup(data: SignupIn):
    name, email, phone = data.name.strip(), data.email.strip().lower(), data.phone.strip()
    role = data.account_type
    if role not in SIGNUP_ROLES:
        fail(400, "Please choose an account type: Donor, Renter or Receiver.")
    if len(name) < 2 or not NAME_RE.match(name):
        fail(400, "Please enter your full name using letters only (no numbers or symbols).")
    if not EMAIL_RE.match(email):
        fail(400, "Please enter a valid email address, like name@example.com.")
    if not PHONE_RE.match(phone):
        fail(400, "Phone number must be exactly 10 digits (numbers only, no letters).")
    check_password(data.password)
    if data.password != data.confirm:
        fail(400, "Passwords do not match.")
    with connect() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            fail(409, "An account with this email already exists. Try logging in.")
        cur = conn.execute(
            "INSERT INTO users (name, email, phone, password_hash, role) VALUES (?,?,?,?,?)",
            (name, email, phone, hash_password(data.password), role))
        conn.commit()
        token = start_session(conn, cur.lastrowid)
        user = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return session_response({"ok": True, "user": user_public(user), "redirect": ROLES[role]["page"]}, token)


@app.post("/api/login")
def api_login(data: LoginIn):
    email = data.email.strip().lower()
    with connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user is None or not verify_password(data.password, user["password_hash"]):
            fail(401, "Incorrect email or password.")
        token = start_session(conn, user["id"])
        return session_response({"ok": True, "user": user_public(user),
                                 "redirect": ROLES[user["role"]]["page"]}, token)


# Forgot password: the person proves who they are with the e-mail AND phone number given at sign-up.
_RESET_TRIES = {}          # email -> times of recent wrong attempts (kept in memory)
_RESET_MAX, _RESET_WINDOW = 5, 15 * 60


@app.post("/api/forgot-password")
def api_forgot_password(data: ForgotIn):
    email = data.email.strip().lower()
    digits = lambda s: re.sub(r"\D", "", s or "")[-10:]          # compare the last 10 digits of the phone
    now = time.time()
    tries = [t for t in _RESET_TRIES.get(email, []) if now - t < _RESET_WINDOW]
    if len(tries) >= _RESET_MAX:
        fail(429, "Too many wrong attempts. Please wait 15 minutes and try again, or ask the admin to help.")
    if not PHONE_RE.match(data.phone.strip()):
        fail(400, "Phone number must be exactly 10 digits (numbers only, no letters).")
    check_password(data.password)
    if data.password != data.confirm:
        fail(400, "Passwords do not match.")
    with connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        ok = user is not None and len(digits(data.phone)) >= 7 and digits(user["phone"]) == digits(data.phone)
        if not ok:
            _RESET_TRIES[email] = tries + [now]
            fail(400, "The email and phone number do not match any account.")   # same message for both, on purpose
        if user["role"] == "admin":
            fail(403, "The admin password cannot be reset here.")
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(data.password), user["id"]))
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))   # log out everywhere
        conn.commit()
    _RESET_TRIES.pop(email, None)
    return {"ok": True, "message": "Password changed. You can log in with your new password now."}


@app.post("/api/logout")
def api_logout(request: Request):
    token = request.cookies.get(COOKIE)
    if token:
        with connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp


# =========================================================================== donate / add equipment
MAGIC = {"png": (b"\x89PNG\r\n\x1a\n",), "jpg": (b"\xff\xd8\xff",), "jpeg": (b"\xff\xd8\xff",),
         "gif": (b"GIF87a", b"GIF89a"), "webp": (b"RIFF",)}


async def save_upload(upload):
    """Save an uploaded photo; returns the stored file name (or None when no photo was chosen)."""
    filename = getattr(upload, "filename", "") or ""
    if not filename:
        return None
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in MAGIC:
        fail(400, "Photo must be a PNG, JPG, WEBP or GIF image.")
    data = await upload.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        fail(413, "That file is too large. Photos must be under 4 MB.")
    ok = data.startswith(MAGIC[ext]) and (ext != "webp" or data[8:12] == b"WEBP")
    if not ok:
        fail(400, "That file is not a valid image.")
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        f.write(data)
    return name


@app.post("/api/equipment")
async def api_create_equipment(request: Request):
    form = await request.form()
    text = lambda key, default="": str(form.get(key) or default).strip()
    with connect() as conn:
        user = require_user(conn, request, "donor", "renter", "admin")
        is_admin = user["role"] == "admin"
        name, category, description = text("name"), text("category"), text("description")
        condition, address = text("condition", "Good"), text("address")
        city = text("city").title()
        ltype = text("listing_type", "donate") if is_admin else ("rent" if user["role"] == "renter" else "donate")
        try:
            price = float(text("price_per_day", "0") or 0)
        except ValueError:
            price = -1
        if len(name) < 3:
            fail(400, "Please give the equipment a name.")
        if category not in CATEGORY_LABEL:
            fail(400, "Please choose a category.")
        if len(description) < 10:
            fail(400, "Please describe the equipment (at least 10 characters).")
        if len(address) < 5 or len(city) < 2:
            fail(400, "Please enter the full pickup address and city.")
        if ltype not in ("rent", "donate"):
            fail(400, "Choose whether this is a donation or a rental.")
        if ltype == "rent" and not (0 < price <= 100000):
            fail(400, "Enter a rental price per day greater than 0.")
        image = await save_upload(form.get("image"))
        if ltype == "donate":
            price = 0
        status = "available" if is_admin else "pending"
        cur = conn.execute(
            """INSERT INTO equipment (name, category, description, condition, address, city,
               price_per_day, listing_type, status, image, owner_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (name, category, description, condition, address, city, price, ltype, status, image, user["id"]))
        conn.commit()
        return {"ok": True, "id": cur.lastrowid, "status": status,
                "message": "Equipment added and published." if is_admin else
                ("Your rental listing was sent. The admin will review it and publish it shortly." if ltype == "rent" else
                 "Thank you for donating! The admin will review your listing and publish it shortly.")}


# =========================================================================== requests (rent / receive)
@app.post("/api/equipment/{item_id}/request")
def api_make_request(item_id: int, data: RequestIn, request: Request):
    with connect() as conn:
        user = require_user(conn, request, "renter", "receiver")
        item = conn.execute("SELECT * FROM equipment WHERE id = ?", (item_id,)).fetchone()
        if item is None or item["status"] != "available":
            fail(404, "Sorry, this equipment is no longer available.")
        if item["owner_id"] == user["id"]:
            fail(403, "This is your own equipment.")
        expected = "rent" if user["role"] == "renter" else "donate"
        if item["listing_type"] != expected:
            fail(403, "Rental items are for Renter accounts and free donations are for Receiver accounts.")
        if conn.execute("SELECT 1 FROM requests WHERE equipment_id=? AND user_id=? AND status='pending'",
                        (item_id, user["id"])).fetchone():
            fail(409, "You already have a pending request for this equipment.")
        note = data.note.strip()[:500]
        start = end = None
        days, total = 0, 0.0
        if item["listing_type"] == "rent":
            try:
                start_d, end_d = date.fromisoformat(data.start_date), date.fromisoformat(data.end_date)
            except ValueError:
                fail(400, "Please choose valid start and end dates.")
            if start_d < date.today():
                fail(400, "The start date cannot be in the past.")
            days = (end_d - start_d).days + 1
            if days < 1 or days > 90:
                fail(400, "Rental period must be between 1 and 90 days.")
            start, end, total = start_d.isoformat(), end_d.isoformat(), days * item["price_per_day"]
        elif len(note) < 5:
            fail(400, "Please tell the donor briefly why you need this equipment.")
        conn.execute(
            """INSERT INTO requests (equipment_id, user_id, kind, start_date, end_date, days, total_cost, note)
               VALUES (?,?,?,?,?,?,?,?)""",
            (item_id, user["id"], item["listing_type"], start, end, days, total, note))
        conn.commit()
        return {"ok": True, "message": "Request sent! Once the admin approves it, the contact details "
                                       "appear in your dashboard."}


@app.post("/api/requests/{req_id}/cancel")
def api_cancel_request(req_id: int, request: Request):
    with connect() as conn:
        user = require_user(conn, request, "renter", "receiver")
        conn.execute("UPDATE requests SET status='cancelled' WHERE id=? AND user_id=? AND status='pending'",
                     (req_id, user["id"]))
        conn.commit()
        return {"ok": True, "message": "Request cancelled."}


# =========================================================================== the three user dashboards
MY_REQUESTS_SQL = """
    SELECT r.*, e.name, e.category, e.image, e.address, e.city, e.price_per_day,
           u.name AS owner_name, u.phone AS owner_phone
    FROM requests r JOIN equipment e ON e.id = r.equipment_id
    JOIN users u ON u.id = e.owner_id
    WHERE r.user_id = ? AND r.kind = ? ORDER BY r.id DESC"""


def due_info(status, kind, end_date):
    """Due-date state of a rental: overdue (end date passed), due_soon (today or tomorrow) or fine."""
    if kind != "rent" or status != "approved" or not end_date:
        return {"overdue": False, "overdue_days": 0, "due_soon": False, "days_left": None}
    delta = (date.fromisoformat(end_date) - date.today()).days
    return {"overdue": delta < 0, "overdue_days": max(-delta, 0),
            "due_soon": 0 <= delta <= 1, "days_left": delta if delta >= 0 else None}


def pretty_date(iso):
    return date.fromisoformat(iso).strftime("%d %b %Y")


def overdue_count(conn, user_id):
    return conn.execute(
        "SELECT COUNT(*) FROM requests WHERE user_id=? AND kind='rent' AND status='approved' AND end_date < ?",
        (user_id, date.today().isoformat())).fetchone()[0]


def my_request_dict(r):
    approved = r["status"] == "approved"
    data = {
        "id": r["id"], "status": r["status"], "kind": r["kind"], "equipment_id": r["equipment_id"],
        "name": r["name"], "image": image_url(r), "city": r["city"], "start_date": r["start_date"],
        "end_date": r["end_date"], "days": r["days"], "total_cost": r["total_cost"],
        "note": r["note"], "created_at": r["created_at"],
        # the owner's phone and the exact address are shown only after the admin approves
        "address": r["address"] if approved else None,
        "owner_name": r["owner_name"] if approved else None,
        "owner_phone": r["owner_phone"] if approved else None,
    }
    data.update(due_info(r["status"], r["kind"], r["end_date"]))
    return data


@app.get("/api/donor/dashboard")
def api_donor_dashboard(request: Request):
    with connect() as conn:
        user = require_user(conn, request, "donor")
        items = conn.execute(
            """SELECT e.*, (SELECT COUNT(*) FROM requests r WHERE r.equipment_id = e.id
                            AND r.status = 'pending') AS waiting
               FROM equipment e WHERE e.owner_id = ? ORDER BY e.id DESC""", (user["id"],)).fetchall()
        interest = conn.execute(
            """SELECT r.*, e.name AS item_name, e.category, e.image, u.name AS who, u.phone AS who_phone
               FROM requests r JOIN equipment e ON e.id = r.equipment_id JOIN users u ON u.id = r.user_id
               WHERE e.owner_id = ? ORDER BY r.id DESC LIMIT 20""", (user["id"],)).fetchall()
        given = conn.execute(
            """SELECT COUNT(*) FROM requests r JOIN equipment e ON e.id = r.equipment_id
               WHERE e.owner_id = ? AND r.status = 'approved' AND r.kind = 'donate'""",
            (user["id"],)).fetchone()[0]
        return {
            "user": user_public(user),
            "stats": {"listed": len(items), "live": sum(1 for i in items if i["status"] == "available"),
                      "waiting_admin": sum(1 for i in items if i["status"] == "pending"), "given": given},
            "items": [equip_dict(i) for i in items],
            "interest": [{
                "id": r["id"], "equipment_id": r["equipment_id"], "status": r["status"], "item_name": r["item_name"],
                "image": image_url({"image": r["image"], "name": r["item_name"], "category": r["category"]}),
                "who": r["who"], "note": r["note"], "created_at": r["created_at"],
                "who_phone": r["who_phone"] if r["status"] == "approved" else None,
            } for r in interest],
        }


@app.get("/api/renter/dashboard")
def api_renter_dashboard(request: Request):
    with connect() as conn:
        user = require_user(conn, request, "renter")
        reqs = conn.execute(MY_REQUESTS_SQL, (user["id"], "rent")).fetchall()
        suggestions = conn.execute(
            """SELECT * FROM equipment WHERE status='available' AND listing_type='rent'
               AND id NOT IN (SELECT equipment_id FROM requests WHERE user_id=? AND status='pending')
               ORDER BY created_at DESC, id DESC LIMIT 4""", (user["id"],)).fetchall()
        requests_out = [my_request_dict(r) for r in reqs]
        mine = conn.execute(
            """SELECT e.*, (SELECT COUNT(*) FROM requests r WHERE r.equipment_id = e.id
                            AND r.status = 'pending') AS waiting
               FROM equipment e WHERE e.owner_id = ? ORDER BY e.id DESC""", (user["id"],)).fetchall()
        rented_to = {}
        for r in conn.execute(
                """SELECT r.equipment_id, r.start_date, r.end_date, u.name AS who, u.phone AS who_phone
                   FROM requests r JOIN equipment e ON e.id = r.equipment_id JOIN users u ON u.id = r.user_id
                   WHERE e.owner_id = ? AND r.status = 'approved' AND r.kind = 'rent'""", (user["id"],)).fetchall():
            rented_to[r["equipment_id"]] = {"who": r["who"], "who_phone": r["who_phone"],
                                            "start_date": r["start_date"], "end_date": r["end_date"]}
        my_items = []
        for e in mine:
            d = equip_dict(e)
            d["waiting"] = e["waiting"]
            d["rented_to"] = rented_to.get(e["id"])
            my_items.append(d)
        # due-date alerts: red for overdue rentals, amber for rentals ending today or tomorrow
        alerts = []
        for r in requests_out:
            if r["overdue"]:
                n = r["overdue_days"]
                alerts.append({"level": "danger", "request_id": r["id"], "name": r["name"],
                               "title": "Rental overdue",
                               "message": f'"{r["name"]}" was due back on {pretty_date(r["end_date"])} - it is '
                                          f'{n} day{"" if n == 1 else "s"} overdue. Please return it to the owner '
                                          f'at once.'})
            elif r["due_soon"]:
                when = "today" if r["days_left"] == 0 else "tomorrow"
                alerts.append({"level": "warning", "request_id": r["id"], "name": r["name"],
                               "title": "Due soon",
                               "message": f'"{r["name"]}" is due back {when} ({pretty_date(r["end_date"])}). '
                                          f'Please arrange the return.'})
        alerts.sort(key=lambda a: a["level"] != "danger")
        return {
            "user": user_public(user),
            "stats": {"active": sum(1 for r in reqs if r["status"] == "approved"),
                      "pending": sum(1 for r in reqs if r["status"] == "pending"),
                      "returned": sum(1 for r in reqs if r["status"] == "returned"),
                      "overdue": sum(1 for r in requests_out if r["overdue"]),
                      "spent": sum(r["total_cost"] for r in reqs if r["status"] in ("approved", "returned"))},
            "alerts": alerts,
            "requests": requests_out,
            "my_items": my_items,
            "suggestions": [equip_dict(s) for s in suggestions],
        }


@app.get("/api/receiver/dashboard")
def api_receiver_dashboard(request: Request):
    with connect() as conn:
        user = require_user(conn, request, "receiver")
        reqs = conn.execute(MY_REQUESTS_SQL, (user["id"], "donate")).fetchall()
        suggestions = conn.execute(
            """SELECT * FROM equipment WHERE status='available' AND listing_type='donate'
               AND id NOT IN (SELECT equipment_id FROM requests WHERE user_id=? AND status='pending')
               ORDER BY created_at DESC, id DESC LIMIT 4""", (user["id"],)).fetchall()
        return {
            "user": user_public(user),
            "stats": {"pending": sum(1 for r in reqs if r["status"] == "pending"),
                      "received": sum(1 for r in reqs if r["status"] == "approved"),
                      "closed": sum(1 for r in reqs if r["status"] in ("rejected", "cancelled")),
                      "total": len(reqs)},
            "requests": [my_request_dict(r) for r in reqs],
            "suggestions": [equip_dict(s) for s in suggestions],
        }


# =========================================================================== admin
@app.get("/api/admin/dashboard")
def api_admin_dashboard(request: Request):
    with connect() as conn:
        user = require_user(conn, request, "admin")
        one = lambda sql: conn.execute(sql).fetchone()[0]
        stats = {
            "users": one("SELECT COUNT(*) FROM users WHERE role != 'admin'"),
            "available": one("SELECT COUNT(*) FROM equipment WHERE status='available'"),
            "pending_items": one("SELECT COUNT(*) FROM equipment WHERE status='pending'"),
            "pending_requests": one("SELECT COUNT(*) FROM requests WHERE status='pending'"),
            "donated": one("SELECT COUNT(*) FROM requests WHERE kind='donate' AND status='approved'"),
            "revenue": one("SELECT COALESCE(SUM(total_cost),0) FROM requests "
                           "WHERE kind='rent' AND status IN ('approved','returned')"),
            "overdue": conn.execute(
                "SELECT COUNT(*) FROM requests WHERE kind='rent' AND status='approved' AND end_date < ?",
                (date.today().isoformat(),)).fetchone()[0],
        }
        items = conn.execute(
            """SELECT e.*, u.name AS owner_name FROM equipment e JOIN users u ON u.id=e.owner_id
               ORDER BY e.id DESC""").fetchall()
        reqs = conn.execute(
            """SELECT r.*, e.name AS item_name, u.name AS user_name, u.phone AS user_phone, u.role AS user_role
               FROM requests r JOIN equipment e ON e.id=r.equipment_id JOIN users u ON u.id=r.user_id
               ORDER BY CASE r.status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END, r.id DESC
               LIMIT 100""").fetchall()
        users = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        chats = conn.execute("SELECT message, created_at FROM chat_logs ORDER BY id DESC LIMIT 15").fetchall()
        by_cat = conn.execute(
            "SELECT category, COUNT(*) n FROM equipment WHERE status IN ('available','unavailable') "
            "GROUP BY category ORDER BY n DESC").fetchall()
        return {
            "user": user_public(user),
            "stats": stats,
            "pending_items": [equip_dict(i) for i in items if i["status"] == "pending"],
            "items": [equip_dict(i) for i in items],
            "requests": [{
                "id": r["id"], "equipment_id": r["equipment_id"], "item_name": r["item_name"],
                "user_name": r["user_name"], "user_phone": r["user_phone"], "user_role": r["user_role"],
                "kind": r["kind"], "status": r["status"], "start_date": r["start_date"],
                "end_date": r["end_date"], "days": r["days"], "total_cost": r["total_cost"],
                "note": r["note"], **due_info(r["status"], r["kind"], r["end_date"]),
            } for r in reqs],
            "users": [{"id": u["id"], "name": u["name"], "email": u["email"], "phone": u["phone"],
                       "role": u["role"], "created_at": u["created_at"]} for u in users],
            "chats": [dict(c) for c in chats],
            "by_cat": [{"category": r["category"], "label": CATEGORY_LABEL.get(r["category"], r["category"]),
                        "n": r["n"]} for r in by_cat],
        }


@app.post("/api/equipment/{item_id}/photo")
async def api_owner_equipment_photo(item_id: int, request: Request):
    """The donor who listed an item can replace its photo with a real one."""
    form = await request.form()
    with connect() as conn:
        user = require_user(conn, request, "donor", "renter")
        row = conn.execute("SELECT owner_id FROM equipment WHERE id=?", (item_id,)).fetchone()
        if row is None or row["owner_id"] != user["id"]:
            fail(403, "You can only change the photo of your own equipment.")
        image = await save_upload(form.get("image"))
        if not image:
            fail(400, "Please choose a photo.")
        conn.execute("UPDATE equipment SET image=? WHERE id=?", (image, item_id))
        conn.commit()
        return {"ok": True, "message": "Photo updated."}


@app.post("/api/admin/equipment/{item_id}/{action}")
def api_admin_equipment(item_id: int, action: str, request: Request):
    with connect() as conn:
        require_user(conn, request, "admin")
        if action == "approve":
            conn.execute("UPDATE equipment SET status='available' WHERE id=?", (item_id,))
            message = "Listing approved and published."
        elif action == "reject":
            conn.execute("UPDATE equipment SET status='rejected' WHERE id=?", (item_id,))
            message = "Listing rejected."
        elif action == "delete":
            conn.execute("DELETE FROM equipment WHERE id=?", (item_id,))
            message = "Listing deleted."
        else:
            fail(404, "Unknown action.")
        conn.commit()
        return {"ok": True, "message": message}


@app.post("/api/admin/requests/{req_id}/{action}")
def api_admin_request(req_id: int, action: str, request: Request):
    with connect() as conn:
        require_user(conn, request, "admin")
        req = conn.execute("SELECT * FROM requests WHERE id=?", (req_id,)).fetchone()
        if req is None:
            fail(404, "Request not found.")
        if action == "approve":
            item = conn.execute("SELECT * FROM equipment WHERE id=?", (req["equipment_id"],)).fetchone()
            if req["status"] != "pending":
                fail(409, "Only pending requests can be approved.")
            if item["status"] != "available":
                fail(409, "That equipment is no longer available, so the request cannot be approved.")
            conn.execute("UPDATE requests SET status='approved' WHERE id=?", (req_id,))
            conn.execute("UPDATE equipment SET status='unavailable' WHERE id=?", (req["equipment_id"],))
            # other people waiting for the same item are declined automatically
            conn.execute("UPDATE requests SET status='rejected' WHERE equipment_id=? AND status='pending'",
                         (req["equipment_id"],))
            message = "Request approved. The requester can now see the contact details."
        elif action == "reject":
            conn.execute("UPDATE requests SET status='rejected' WHERE id=? AND status='pending'", (req_id,))
            message = "Request rejected."
        elif action == "returned":
            if req["status"] != "approved":
                fail(409, "Only approved requests can be marked as returned.")
            conn.execute("UPDATE requests SET status='returned' WHERE id=?", (req_id,))
            conn.execute("UPDATE equipment SET status='available' WHERE id=?", (req["equipment_id"],))
            message = "Marked as returned - the equipment is available again."
        else:
            fail(404, "Unknown action.")
        conn.commit()
        return {"ok": True, "message": message}


@app.delete("/api/admin/users/{user_id}")
def api_admin_delete_user(user_id: int, request: Request):
    with connect() as conn:
        admin = require_user(conn, request, "admin")
        target = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if target is None:
            fail(404, "User not found.")
        if target["role"] == "admin" or target["id"] == admin["id"]:
            fail(400, "Admin accounts cannot be deleted.")
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        conn.commit()
        return {"ok": True, "message": "User deleted."}


# =========================================================================== AI assistant
@app.post("/api/assistant")
def api_assistant(data: AssistantIn, request: Request):
    message = data.message[:500]
    with connect() as conn:
        user = current_user(conn, request)
        reply, rows, predictions, source = answer(message, conn)   # uses the pickled model
        if message.strip():
            conn.execute("INSERT INTO chat_logs (user_id, message, reply) VALUES (?,?,?)",
                         (user["id"] if user else None, message, reply))
            conn.commit()
        items = [{"id": r["id"], "name": r["name"], "city": r["city"], "price": price_label(r),
                  "image": image_url(r), "url": f"/item?id={r['id']}"} for r in rows]
    return {"reply": reply, "items": items, "predictions": predictions, "source": source}


@app.get("/api/assistant/status")
def api_assistant_status():
    return model_status()