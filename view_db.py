"""Show what is stored in the CareLoop database: equipment (price or free) and requests (due dates).
Run:  python view_db.py
"""
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("MEDISHARE_DB") or os.path.join(BASE, "medishare.db")

if not os.path.exists(DB):
    sys.exit(f"Database not found: {DB}\nStart the server once (uvicorn main:app --reload) and it will be created.")

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row


def table(title, rows, headers):
    print(f"\n=== {title} ({len(rows)}) ===")
    if not rows:
        print("  (nothing yet)")
        return
    data = [[("" if v is None else str(v)) for v in r] for r in rows]
    w = [max(len(h), *(len(r[i]) for r in data)) for i, h in enumerate(headers)]
    line = "  ".join(h.ljust(w[i]) for i, h in enumerate(headers))
    print(line)
    print("-" * len(line))
    for r in data:
        print("  ".join(r[i].ljust(w[i]) for i in range(len(headers))))


print("Database file:", DB)

table("EQUIPMENT  (price / free)", [
    (r["id"], r["name"], "Rent" if r["listing_type"] == "rent" else "Donate",
     f"Rs {r['price_per_day']:.0f} per day" if r["listing_type"] == "rent" else "FREE",
     r["status"], r["city"], r["owner"] or "", r["address"])
    for r in con.execute("""SELECT e.*, u.name AS owner FROM equipment e
                            LEFT JOIN users u ON u.id = e.owner_id ORDER BY e.id""")],
    ["ID", "Equipment", "Type", "Cost", "Status", "City", "Owner", "Address"])

table("RENTALS AND REQUESTS  (due dates)", [
    (r["id"], r["item"], r["person"], r["phone"], r["kind"], r["start_date"] or "-",
     r["end_date"] or "-", r["days"] or "-",
     f"Rs {r['total_cost']:.0f}" if r["kind"] == "rent" else "FREE", r["status"])
    for r in con.execute("""SELECT r.*, e.name AS item, u.name AS person, u.phone AS phone
                            FROM requests r JOIN equipment e ON e.id = r.equipment_id
                            JOIN users u ON u.id = r.user_id ORDER BY r.id""")],
    ["ID", "Equipment", "Person", "Phone", "Type", "Start", "Due date", "Days", "Total", "Status"])

table("USERS", [(r["id"], r["name"], r["email"], r["phone"], r["role"])
                for r in con.execute("SELECT * FROM users ORDER BY id")],
      ["ID", "Name", "Email", "Phone", "Role"])

if con.execute("SELECT 1 FROM sqlite_master WHERE name='email_log'").fetchone():
    table("EMAILS  (sent / saved in outbox / failed)", [
        (r["id"], r["created_at"], r["to_email"], r["subject"], r["kind"], r["status"], r["error"] or "")
        for r in con.execute("SELECT * FROM email_log ORDER BY id")],
        ["ID", "Time", "To", "Subject", "Type", "Status", "Error"])
else:
    print("\n=== EMAILS ===\n  (no emails yet - the table is created when the first email is triggered)")

if con.execute("SELECT 1 FROM sqlite_master WHERE name='payments'").fetchone():
    table("PAYMENTS  (virtual - no real money)", [
        (r["id"], r["created_at"], r["person"], r["item"], f"Rs {r['amount']:.0f}", r["method"], r["detail"], r["txn_id"], r["status"])
        for r in con.execute("""SELECT p.*, u.name AS person, e.name AS item FROM payments p
                                JOIN users u ON u.id = p.user_id JOIN requests q ON q.id = p.request_id
                                JOIN equipment e ON e.id = q.equipment_id ORDER BY p.id""")],
        ["ID", "Time", "Paid by", "Equipment", "Amount", "Method", "Detail", "Transaction", "Status"])