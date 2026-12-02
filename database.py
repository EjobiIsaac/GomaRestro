import sqlite3
import os
import datetime

# Persistent AppData/User folder so .exe updates never wipe client data
BASE_DIR = os.path.join(os.path.expanduser("~"), "GomaRestro")
os.makedirs(BASE_DIR, exist_ok=True)
DB_PATH = os.path.join(BASE_DIR, "goma_restro.db")
BACKUP_DIR = os.path.join(BASE_DIR, "Backups")
RECEIPTS_DIR = os.path.join(BASE_DIR, "Receipts")
os.makedirs(BACKUP_DIR, exist_ok=True)
os.makedirs(RECEIPTS_DIR, exist_ok=True)


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    # 1. Business Settings & Printer Config
    cur.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        business_name TEXT DEFAULT 'Savvy Lounge & Restaurant',
        phone TEXT DEFAULT '0770 960 837',
        location TEXT DEFAULT 'Mukono - Seeta, Uganda',
        tin TEXT DEFAULT '',
        vat_percent REAL DEFAULT 0.0,
        service_charge REAL DEFAULT 0.0,
        receipt_footer TEXT DEFAULT 'Thank you for dining with us!',
        kitchen_printer TEXT DEFAULT '',
        bar_printer TEXT DEFAULT '',
        cashier_printer TEXT DEFAULT '',
        happy_hour_active INTEGER DEFAULT 0,
        happy_hour_discount REAL DEFAULT 0.0
    )
    """)

    # 2. Staff & Role-Based PINs
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        role TEXT NOT NULL, -- Admin, Manager, Cashier, Waiter, Bartender
        pin TEXT UNIQUE NOT NULL,
        active INTEGER DEFAULT 1
    )
    """)

    # 3. Floor Plan Tables & VIP Booths
    cur.execute("""
    CREATE TABLE IF NOT EXISTS tables (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        zone TEXT DEFAULT 'Main Hall', -- Main Hall, VIP Lounge, Garden, Bar Counter
        capacity INTEGER DEFAULT 4,
        status TEXT DEFAULT 'Free'     -- Free, Occupied, Billed
    )
    """)

    # 4. Menu & Bar Tot/Bottle Inventory
    # routing: 'KITCHEN' or 'BAR'
    # stock_mode: 'UNIT' (plates, bottles, cans) or 'ML' (liquor bottles sold by tot/shot)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS menu (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        routing TEXT DEFAULT 'KITCHEN',
        price REAL NOT NULL,
        cost REAL DEFAULT 0.0,
        stock_mode TEXT DEFAULT 'UNIT',
        stock_qty REAL DEFAULT 0.0,       -- Units OR total milliliters (ml)
        bottle_size_ml REAL DEFAULT 750.0,
        pour_ml REAL DEFAULT 30.0,        -- ml deducted per tot/shot if stock_mode='ML'
        low_stock_alert REAL DEFAULT 10.0,
        available INTEGER DEFAULT 1,
        updated_at TEXT,
        sync_status INTEGER DEFAULT 0
    )
    """)

    # 5. Open & Closed Guest Tabs (Supports multiple rounds per table!)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS tabs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tab_code TEXT UNIQUE NOT NULL,
        table_id INTEGER,
        table_name TEXT NOT NULL,
        customer_name TEXT DEFAULT 'Walk-in Guest',
        waiter_name TEXT NOT NULL,
        status TEXT DEFAULT 'OPEN',       -- OPEN, CLOSED, VOIDED
        subtotal REAL DEFAULT 0.0,
        discount_amount REAL DEFAULT 0.0,
        vat_amount REAL DEFAULT 0.0,
        service_amount REAL DEFAULT 0.0,
        grand_total REAL DEFAULT 0.0,
        paid_cash REAL DEFAULT 0.0,
        paid_mtn_momo REAL DEFAULT 0.0,
        paid_airtel REAL DEFAULT 0.0,
        paid_card_vip REAL DEFAULT 0.0,
        settled_by TEXT DEFAULT '',
        opened_at TEXT NOT NULL,
        closed_at TEXT DEFAULT '',
        sync_status INTEGER DEFAULT 0,
        FOREIGN KEY(table_id) REFERENCES tables(id)
    )
    """)

    # 6. Line Items Inside Each Tab (Tracks KOT/BOT status & Voids)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS tab_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tab_id INTEGER NOT NULL,
        menu_id INTEGER NOT NULL,
        item_name TEXT NOT NULL,
        routing TEXT NOT NULL,            -- KITCHEN or BAR
        qty INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        line_total REAL NOT NULL,
        note TEXT DEFAULT '',
        prep_status TEXT DEFAULT 'PENDING', -- PENDING, READY, SERVED, VOIDED
        added_by TEXT NOT NULL,
        voided_by TEXT DEFAULT '',
        void_reason TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        sync_status INTEGER DEFAULT 0,
        FOREIGN KEY(tab_id) REFERENCES tabs(id)
    )
    """)

    # 7. Shift Handover & Blind Bar Stock Count (Anti-Theft)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS shift_audits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shift_date TEXT NOT NULL,
        staff_name TEXT NOT NULL,
        item_name TEXT NOT NULL,
        expected_qty REAL NOT NULL,
        physical_qty REAL NOT NULL,
        variance REAL NOT NULL,
        variance_value REAL NOT NULL,
        created_at TEXT NOT NULL,
        sync_status INTEGER DEFAULT 0
    )
    """)

    # 8. Security & Activity Log
    cur.execute("""
    CREATE TABLE IF NOT EXISTS activity_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_name TEXT NOT NULL,
        role TEXT NOT NULL,
        action TEXT NOT NULL,
        is_alert INTEGER DEFAULT 0,       -- 1 = Flagged for Mobile Owner Dashboard (voids/discounts)
        created_at TEXT NOT NULL,
        sync_status INTEGER DEFAULT 0
    )
    """)

    # Seed Default Settings
    if cur.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 0:
        cur.execute("INSERT INTO settings (id, business_name) VALUES (1, 'GomaRestro Lounge & Grill')")

    # Seed Default Staff
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (name, role, pin) VALUES (?, ?, ?)",
            [
                ("Owner / Admin", "Admin", "1234"),
                ("Manager", "Manager", "9999"),
                ("Sarah Cashier", "Cashier", "2222"),
                ("John Waiter", "Waiter", "1111"),
                ("David Bartender", "Bartender", "3333"),
            ],
        )

    # Seed Default Floor Plan
    if cur.execute("SELECT COUNT(*) FROM tables").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO tables (name, zone, capacity) VALUES (?, ?, ?)",
            [
                ("Table 1", "Main Hall", 4),
                ("Table 2", "Main Hall", 4),
                ("Table 3", "Main Hall", 6),
                ("VIP Booth 1", "VIP Lounge", 8),
                ("VIP Booth 2", "VIP Lounge", 8),
                ("Garden 1", "Garden", 6),
                ("Garden 2", "Garden", 6),
                ("Bar Stool 1", "Bar Counter", 2),
                ("Bar Stool 2", "Bar Counter", 2),
            ],
        )

    # Seed Default Menu (Demonstrating Unit Items + Tot/Bottle Liquor Items)
    if cur.execute("SELECT COUNT(*) FROM menu").fetchone()[0] == 0:
        ts = now_str()
        demo_menu = [
            # (name, category, routing, price, cost, stock_mode, stock_qty, bottle_size_ml, pour_ml, low_stock_alert)
            ("Full Grilled Chicken", "Food", "KITCHEN", 35000, 16000, "UNIT", 25, 0, 0, 5),
            ("Beef Pilau & Kachumbari", "Food", "KITCHEN", 18000, 8000, "UNIT", 40, 0, 0, 8),
            ("Goat Muchomo Platter", "Food", "KITCHEN", 30000, 14000, "UNIT", 20, 0, 0, 5),
            ("Special Rolex", "Food", "KITCHEN", 8000, 3500, "UNIT", 50, 0, 0, 10),
            ("Nile Special (500ml)", "Beers", "BAR", 8000, 4800, "UNIT", 120, 0, 0, 24),
            ("Club Pilsener (500ml)", "Beers", "BAR", 8000, 4800, "UNIT", 120, 0, 0, 24),
            ("Soda (300ml)", "Soft Drinks", "BAR", 4000, 2200, "UNIT", 96, 0, 0, 20),
            ("Mineral Water (500ml)", "Soft Drinks", "BAR", 3000, 1200, "UNIT", 100, 0, 0, 20),
            # Liquor sold by 30ml Tot from 750ml bottles (e.g. 5 bottles = 3750ml)
            ("Jameson Tot (30ml)", "Spirits & Tots", "BAR", 10000, 4200, "ML", 3750, 750, 30, 750),
            ("Uganda Waragi Tot (30ml)", "Spirits & Tots", "BAR", 4000, 1400, "ML", 3750, 750, 30, 750),
            ("Black Label Tot (30ml)", "Spirits & Tots", "BAR", 12000, 5000, "ML", 3000, 750, 30, 750),
        ]
        for row in demo_menu:
            cur.execute(
                """INSERT INTO menu
                   (name, category, routing, price, cost, stock_mode, stock_qty, bottle_size_ml, pour_ml, low_stock_alert, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (*row, ts),
            )

    conn.commit()
    conn.close()


def log_activity(user_name, role, action, is_alert=0):
    conn = get_db()
    conn.execute(
        "INSERT INTO activity_log (user_name, role, action, is_alert, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_name, role, action, is_alert, now_str()),
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("GomaRestro PRO Database initialized at:", DB_PATH)
