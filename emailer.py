"""CareLoop - e-mail notifications.

Sends e-mails when someone signs up, requests / rents equipment, a request is approved / rejected /
returned, and when a rental is due soon or overdue.

REAL e-mail  : set these environment variables before starting the server (Gmail example):
    SMTP_HOST=smtp.gmail.com   SMTP_PORT=587
    SMTP_USER=youraddress@gmail.com
    SMTP_PASSWORD=your-16-letter-app-password     (Google Account > Security > App passwords)
    SMTP_FROM="CareLoop <youraddress@gmail.com>"  (optional)
DEMO mode    : if SMTP_HOST is not set, nothing is sent - every e-mail is saved as a text file in the
               'outbox' folder so you can show it in your project demo.
Every e-mail (sent / saved / failed) is also recorded in the 'email_log' table.
"""
import os
import smtplib
import threading
import time
from datetime import date, datetime
from email.message import EmailMessage

from database import BASE_DIR, connect

OUTBOX = os.path.join(BASE_DIR, "outbox")
APP_NAME = "CareLoop"


def _cfg():
    return (os.environ.get("SMTP_HOST", "").strip(), int(os.environ.get("SMTP_PORT", "587") or 587),
            os.environ.get("SMTP_USER", "").strip(), os.environ.get("SMTP_PASSWORD", "").strip())


def mode():
    return "smtp" if _cfg()[0] else "demo"


def _ensure_table(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS email_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, to_email TEXT NOT NULL, subject TEXT NOT NULL,
        kind TEXT NOT NULL, ref TEXT, status TEXT NOT NULL, error TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")


def _deliver(to, subject, body, kind, ref):
    status, error = "saved", None
    try:
        host, port, user, pw = _cfg()
        if host:
            msg = EmailMessage()
            msg["From"] = os.environ.get("SMTP_FROM") or user or f"{APP_NAME} <no-reply@localhost>"
            msg["To"], msg["Subject"] = to, subject
            msg.set_content(body)
            with smtplib.SMTP(host, port, timeout=20) as s:
                s.starttls()
                if user:
                    s.login(user, pw)
                s.send_message(msg)
            status = "sent"
        else:
            os.makedirs(OUTBOX, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            safe = "".join(c if c.isalnum() else "_" for c in to)
            with open(os.path.join(OUTBOX, f"{stamp}_{safe}.txt"), "w", encoding="utf-8") as f:
                f.write(f"To: {to}\nSubject: {subject}\n\n{body}\n")
    except Exception as exc:  # never break the website because of mail
        status, error = "failed", str(exc)[:300]
    try:
        with connect() as conn:
            _ensure_table(conn)
            conn.execute("INSERT INTO email_log (to_email, subject, kind, ref, status, error) VALUES (?,?,?,?,?,?)",
                         (to, subject, kind, ref, status, error))
            conn.commit()
    except Exception:
        pass


def send(to, subject, body, kind="info", ref=None):
    """Send in the background so the web page never waits for the mail server."""
    if not to:
        return
    threading.Thread(target=_deliver, args=(to, subject, body + f"\n\n- Team {APP_NAME}", kind, ref),
                     daemon=True).start()


def _pd(iso):
    return date.fromisoformat(iso).strftime("%d %b %Y")


def _already(conn, kind, ref):
    _ensure_table(conn)
    return conn.execute("SELECT 1 FROM email_log WHERE kind=? AND ref=? AND status!='failed'",
                        (kind, ref)).fetchone() is not None


# --------------------------------------------------------------------------- reminders
def run_reminders():
    """E-mail renters whose rental ends today/tomorrow, or is overdue (overdue: once a day).
    Returns how many mails were queued."""
    today, count = date.today(), 0
    with connect() as conn:
        _ensure_table(conn)
        rows = conn.execute(
            """SELECT r.id, r.end_date, r.total_cost, e.name AS item, u.name AS uname, u.email AS uemail,
                      o.name AS oname, o.phone AS ophone
               FROM requests r JOIN equipment e ON e.id=r.equipment_id
               JOIN users u ON u.id=r.user_id JOIN users o ON o.id=e.owner_id
               WHERE r.kind='rent' AND r.status='approved' AND r.end_date IS NOT NULL""").fetchall()
        for r in rows:
            left = (date.fromisoformat(r["end_date"]) - today).days
            if left < 0:
                kind, ref = "overdue", f"{r['id']}:{today.isoformat()}"
                subject = f"OVERDUE: please return {r['item']}"
                body = (f"Hello {r['uname']},\n\nYour rental of {r['item']} was due on {_pd(r['end_date'])} and is "
                        f"now {-left} day(s) overdue. Please return it to {r['oname']} (phone {r['ophone']}) "
                        f"as soon as possible.")
            elif left <= 1:
                kind, ref = "due_soon", f"{r['id']}:{r['end_date']}"
                when = "today" if left == 0 else "tomorrow"
                subject = f"Reminder: {r['item']} is due {when}"
                body = (f"Hello {r['uname']},\n\nYour rental of {r['item']} ends {when} ({_pd(r['end_date'])}). "
                        f"Please return it to {r['oname']} (phone {r['ophone']}).")
            else:
                continue
            if not _already(conn, kind, ref):
                send(r["uemail"], subject, body, kind, ref)
                count += 1
    return count


def start_scheduler(hours=6):
    def loop():
        time.sleep(5)
        while True:
            try:
                run_reminders()
            except Exception:
                pass
            time.sleep(hours * 3600)
    threading.Thread(target=loop, daemon=True).start()


# --------------------------------------------------------------------------- ready-made messages
def welcome(name, email, role):
    send(email, f"Welcome to {APP_NAME}!", f"Hello {name},\n\nYour {role} account has been created. "
         "You can log in any time and start using the website.", "welcome", email)


def request_received(user, item, req_id, total, start, end):
    cost = (f"Rental: {_pd(start)} to {_pd(end)}, total Rs. {total:g}\n" if start else "Free donation request\n")
    send(user["email"], f"We received your request for {item['name']}",
         f"Hello {user['name']},\n\nYour request for {item['name']} was sent.\n{cost}"
         "You will get another e-mail when the admin approves or rejects it.", "request", f"req{req_id}")


def request_decision(req, item, user, owner, action):
    if action == "approve":
        due = f"\nPlease return it by {_pd(req['end_date'])}. Total to pay: Rs. {req['total_cost']:g}." if req["end_date"] else ""
        send(user["email"], f"Approved: {item['name']}",
             f"Hello {user['name']},\n\nYour request for {item['name']} is APPROVED.\n"
             f"Owner: {owner['name']}, phone {owner['phone']}.{due}", "approved", f"req{req['id']}")
        send(owner["email"], f"{item['name']} will be collected by {user['name']}",
             f"Hello {owner['name']},\n\nYour equipment {item['name']} was approved for {user['name']} "
             f"(phone {user['phone']}).", "approved_owner", f"req{req['id']}")
    elif action == "reject":
        send(user["email"], f"Request not approved: {item['name']}",
             f"Hello {user['name']},\n\nSorry, your request for {item['name']} could not be approved. "
             "Please browse other equipment.", "rejected", f"req{req['id']}")
    elif action == "returned":
        send(user["email"], f"Thank you - {item['name']} returned",
             f"Hello {user['name']},\n\nWe recorded that {item['name']} was returned. Thank you!",
             "returned", f"req{req['id']}")


def payment_receipt(user, req, txn, method, detail):
    label = {"upi": "UPI", "card": "Card", "netbanking": "Net banking"}.get(method, method)
    send(user["email"], f"Payment received - Rs. {req['total_cost']:g} for {req['item_name']}",
         f"Hello {user['name']},\n\nYour (virtual) payment was successful.\n\nItem: {req['item_name']}\n"
         f"Rental: {_pd(req['start_date'])} to {_pd(req['end_date'])} ({req['days']} days)\n"
         f"Amount paid: Rs. {req['total_cost']:g}\nMethod: {label} ({detail})\nTransaction ID: {txn}\n\n"
         "Please return the equipment by the due date.", "payment", f"pay{req['id']}")