import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import os
import shutil
import datetime

import savvy_license
from database import get_db, init_db, log_activity, now_str, DB_PATH, BACKUP_DIR
from printer import build_kot_bot_tickets, build_customer_bill, dispatch_to_printer

init_db()


class GomaRestroApp:
    def __init__(self, root):
        self.root = root
        self.current_user = None
        self.lic_info = savvy_license.check_license()

        self.root.geometry("1220x740")
        self.root.minsize(1080, 660)
        self.root.configure(bg="#0f172a")

        self.setup_styles()
        self.build_shell()

        if self.lic_info["status"] in ("expired", "tampered"):
            self.show_activation_dialog(blocking=True)
        else:
            self.prompt_staff_login()

    def setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TNotebook", background="#e2e8f0", borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=[14, 8])
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=28)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#1e293b", foreground="white")

    def get_settings(self):
        conn = get_db()
        row = conn.execute("SELECT * FROM settings WHERE id=1").fetchone()
        conn.close()
        return dict(row)

    def build_shell(self):
        s = self.get_settings()
        self.root.title(f"GomaRestro PRO — {s['business_name']}")

        top = tk.Frame(self.root, bg="#0f172a", height=58)
        top.pack(fill="x")
        top.pack_propagate(False)

        self.brand_lbl = tk.Label(
            top,
            text=f"🍽️ GomaRestro PRO  |  {s['business_name']}",
            fg="#f8fafc",
            bg="#0f172a",
            font=("Segoe UI", 14, "bold"),
        )
        self.brand_lbl.pack(side="left", padx=16)

        lic_txt = (
            f"LICENSED ({self.lic_info['days_left']}d)"
            if self.lic_info["status"] == "licensed" and self.lic_info["days_left"] < 9000
            else "FULL LICENSE"
            if self.lic_info["status"] == "licensed"
            else f"TRIAL: {self.lic_info['days_left']} DAYS LEFT"
        )
        lic_bg = "#16a34a" if self.lic_info["status"] == "licensed" else "#d97706"
        self.lic_btn = tk.Button(
            top,
            text=f"🔑 {lic_txt}",
            bg=lic_bg,
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self.show_activation_dialog(blocking=False),
        )
        self.lic_btn.pack(side="right", padx=12)

        tk.Button(
            top,
            text="👤 Switch Staff PIN",
            bg="#0284c7",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.prompt_staff_login,
        ).pack(side="right", padx=6)

        self.user_lbl = tk.Label(
            top,
            text="Locked — Login Required",
            fg="#38bdf8",
            bg="#0f172a",
            font=("Segoe UI", 10, "bold"),
        )
        self.user_lbl.pack(side="right", padx=12)

                self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=8, pady=8)

        self.tab_floor = tk.Frame(self.nb, bg="#f1f5f9")
        self.tab_queues = tk.Frame(self.nb, bg="#f1f5f9")
        self.tab_menu = tk.Frame(self.nb, bg="#f1f5f9")
        self.tab_audit = tk.Frame(self.nb, bg="#f1f5f9")
        self.tab_reports = tk.Frame(self.nb, bg="#f1f5f9")
        self.tab_settings = tk.Frame(self.nb, bg="#f1f5f9")

        self.nb.add(self.tab_floor, text="🛋️ Tables & Lounge Tabs")
        self.nb.add(self.tab_queues, text="🔥 Kitchen (KOT) & Bar (BOT)")
        self.nb.add(self.tab_menu, text="🍾 Menu & Tot/Bottle Stock")
        self.nb.add(self.tab_audit, text="🛡️ Shift Stock Audit")
        self.nb.add(self.tab_reports, text="📊 Z-Report & Sales")
        self.nb.add(self.tab_settings, text="⚙️ Settings & Staff")

        self.build_floor_tab()
        self.build_queues_tab()
        self.build_menu_tab()
        self.build_audit_tab()
        self.build_reports_tab()
        self.build_settings_tab()

    def show_activation_dialog(self, blocking=False):
        win = tk.Toplevel(self.root)
        win.title("Savvy Soft Technologies — Software Activation")
        win.geometry("480x320")
        win.configure(bg="#0f172a")
        win.grab_set()
        if blocking:
            win.protocol("WM_DELETE_WINDOW", self.root.destroy)
        

        tk.Label(win, text="SAVVY SOFT TECHNOLOGIES", fg="#38bdf8", bg="#0f172a", font=("Segoe UI", 13, "bold")).pack(pady=(16, 2))
        tk.Label(win, text="Mukono - Seeta, Uganda  |  0770 960 837 / 0702 788 215", fg="#94a3b8", bg="#0f172a", font=("Segoe UI", 9)).pack()
        
        status_msg = self.lic_info.get("message", f"Status: {self.lic_info['status'].upper()} ({self.lic_info['days_left']} days remaining)")
        tk.Label(win, text=status_msg, fg="#fbbf24", bg="#0f172a", font=("Segoe UI", 10, "bold")).pack(pady=10)

        mid_frame = tk.Frame(win, bg="#1e293b", padx=12, pady=8)
        mid_frame.pack(fill="x", padx=24)
        tk.Label(mid_frame, text="Your Machine ID (Send to Savvy Soft):", fg="#cbd5e1", bg="#1e293b", font=("Segoe UI", 9)).pack(anchor="w")
        mid_entry = tk.Entry(mid_frame, font=("Consolas", 13, "bold"), justify="center", fg="#0f172a")
        mid_entry.insert(0, self.lic_info["machine_id"])
        mid_entry.config(state="readonly")
        mid_entry.pack(fill="x", pady=4)

        tk.Label(win, text="Enter Activation Key:", fg="white", bg="#0f172a", font=("Segoe UI", 10)).pack(pady=(10, 2))
        key_entry = tk.Entry(win, font=("Consolas", 11), justify="center")
        key_entry.pack(fill="x", padx=24, ipady=5)

        def do_activate():
            if savvy_license.activate_key(key_entry.get()):
                self.lic_info = savvy_license.check_license()
                self.lic_btn.config(text="🔑 FULL LICENSE", bg="#16a34a")
                messagebox.showinfo("Activated", "GomaRestro PRO has been activated successfully!")
                win.destroy()
                if not self.current_user:
                    self.prompt_staff_login()
            else:
                messagebox.showerror("Invalid Key", "License key is invalid for this PC. Check with Savvy Soft Technologies.")

        tk.Button(win, text="✅ Activate License Key", bg="#16a34a", fg="white", font=("Segoe UI", 11, "bold"), command=do_activate).pack(pady=14, ipadx=16, ipady=4)

    def prompt_staff_login(self):
        pin = simpledialog.askstring(
            "Staff PIN Login",
            "Enter your Staff PIN:\n(Default Demo: Admin 1234 | Manager 9999 | Cashier 2222 | Waiter 1111)",
            show="*",
            parent=self.root,
        )
        if not pin:
            if not self.current_user:
                self.root.destroy()
            return

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE pin=? AND active=1", (pin.strip(),)).fetchone()
        conn.close()

        if user:
            self.current_user = dict(user)
            self.user_lbl.config(text=f"Staff: {self.current_user['name']} [{self.current_user['role']}]")
            log_activity(self.current_user["name"], self.current_user["role"], "Logged into POS terminal")
            self.refresh_all()
        else:
            messagebox.showerror("Access Denied", "Invalid or inactive Staff PIN.")
            if not self.current_user:
                self.prompt_staff_login()

    def verify_manager_pin(self, action_desc):
        if self.current_user and self.current_user["role"] in ("Admin", "Manager"):
            return self.current_user["name"]
        pin = simpledialog.askstring("Manager Override Required", f"Manager/Admin PIN required to:\n{action_desc}", show="*", parent=self.root)
        if not pin:
            return None
        conn = get_db()
        mgr = conn.execute("SELECT name FROM users WHERE pin=? AND role IN ('Admin', 'Manager') AND active=1", (pin.strip(),)).fetchone()
        conn.close()
        if not mgr:
            messagebox.showerror("Override Denied", "Invalid Manager/Admin PIN.")
            return None
        return mgr["name"]

    def build_floor_tab(self):
        bar = tk.Frame(self.tab_floor, bg="#f1f5f9")
        bar.pack(fill="x", padx=14, pady=10)
        tk.Label(bar, text="Tap a Table or VIP Booth to Open / Add to Tab", font=("Segoe UI", 12, "bold"), bg="#f1f5f9", fg="#0f172a").pack(side="left")

        self.hh_var = tk.IntVar(value=self.get_settings()["happy_hour_active"])
        tk.Checkbutton(bar, text="🍻 Happy Hour Active", variable=self.hh_var, bg="#fef3c7", fg="#92400e", font=("Segoe UI", 10, "bold"), padx=10, pady=4, command=self.toggle_happy_hour).pack(side="right", padx=6)
        tk.Button(bar, text="🔄 Refresh Floor", bg="#0f172a", fg="white", font=("Segoe UI", 9, "bold"), command=self.refresh_floor).pack(side="right", padx=6)

        self.floor_grid = tk.Frame(self.tab_floor, bg="#f1f5f9")
        self.floor_grid.pack(fill="both", expand=True, padx=14, pady=6)

    def toggle_happy_hour(self):
        mgr = self.verify_manager_pin("Toggle Happy Hour Pricing")
        if not mgr:
            self.hh_var.set(self.get_settings()["happy_hour_active"])
            return
        conn = get_db()
        conn.execute("UPDATE settings SET happy_hour_active=? WHERE id=1", (self.hh_var.get(),))
        conn.commit()
        conn.close()
        log_activity(mgr, "Manager", f"Turned Happy Hour {'ON' if self.hh_var.get() else 'OFF'}", is_alert=1)

    def refresh_floor(self):
        for w in self.floor_grid.winfo_children():
            w.destroy()
        conn = get_db()
        tables = conn.execute("SELECT * FROM tables ORDER BY id").fetchall()
        open_tabs = {r["table_id"]: dict(r) for r in conn.execute("SELECT * FROM tabs WHERE status='OPEN'").fetchall()}
        conn.close()

        for idx, t in enumerate(tables):
            tab = open_tabs.get(t["id"])
            is_occ = tab is not None
            bg_col = "#dc2626" if is_occ else "#16a34a"
            card = tk.Frame(self.floor_grid, bg=bg_col, padx=12, pady=12)
            card.grid(row=idx // 3, column=idx % 3, padx=10, pady=10, sticky="nsew")

            tk.Label(card, text=f"{t['name']}  ({t['zone']})", bg=bg_col, fg="white", font=("Segoe UI", 12, "bold")).pack(anchor="w")
            info = (
                f"OPEN TAB: {tab['tab_code']}  |  Guest: {tab['customer_name']}\nWaiter: {tab['waiter_name']}  |  Running Bill: UGX {int(tab['grand_total']):,}"
                if is_occ
                else f"FREE  |  Seats: {t['capacity']}\nReady for new guest or lounge tab"
            )
            tk.Label(card, text=info, bg=bg_col, fg="#f8fafc", font=("Segoe UI", 9), justify="left").pack(anchor="w", pady=6)
            tk.Button(card, text="➕ Manage Tab / Add Round / Settle" if is_occ else "➕ Open New Tab", bg="white", fg="#0f172a", font=("Segoe UI", 9, "bold"), relief="flat", padx=10, pady=4, command=lambda tbl=dict(t): self.open_tab_window(tbl)).pack(anchor="e")

        for c in range(3):
            self.floor_grid.grid_columnconfigure(c, weight=1)
            def open_tab_window(self, table_dict):
        if not self.current_user:
            self.prompt_staff_login()
            return

        conn = get_db()
        tab = conn.execute("SELECT * FROM tabs WHERE table_id=? AND status='OPEN'", (table_dict["id"],)).fetchone()

        if not tab:
            guest = simpledialog.askstring("New Guest Tab", f"Guest / VIP Tab Name for {table_dict['name']} (Leave blank for Walk-in):", parent=self.root)
            if guest is None:
                conn.close()
                return
            guest_name = guest.strip() or "Walk-in Guest"
            code = f"TAB-{datetime.datetime.now().strftime('%H%M%S')}"
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO tabs (tab_code, table_id, table_name, customer_name, waiter_name, status, opened_at) VALUES (?, ?, ?, ?, ?, 'OPEN', ?)",
                (code, table_dict["id"], table_dict["name"], guest_name, self.current_user["name"], now_str()),
            )
            conn.execute("UPDATE tables SET status='Occupied' WHERE id=?", (table_dict["id"],))
            conn.commit()
            tab = conn.execute("SELECT * FROM tabs WHERE id=?", (cur.lastrowid,)).fetchone()
            log_activity(self.current_user["name"], self.current_user["role"], f"Opened {code} on {table_dict['name']}")

        tab = dict(tab)
        conn.close()

        win = tk.Toplevel(self.root)
        win.title(f"{tab['table_name']} — {tab['tab_code']} ({tab['customer_name']})")
        win.geometry("1040x640")
        win.configure(bg="#f8fafc")
        win.grab_set()

        pending_round = []

        left = tk.Frame(win, bg="#f8fafc", width=480)
        left.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        tk.Label(left, text="1. Select Items for Next Round", font=("Segoe UI", 11, "bold"), bg="#f8fafc").pack(anchor="w")

        search_var = tk.StringVar()
        tk.Entry(left, textvariable=search_var, font=("Segoe UI", 10)).pack(fill="x", pady=4)

        menu_tree = ttk.Treeview(left, columns=("ID", "Item", "Route", "Price", "Stock"), show="headings", height=13)
        for col, w in [("ID", 35), ("Item", 185), ("Route", 70), ("Price", 85), ("Stock", 95)]:
            menu_tree.heading(col, text=col)
            menu_tree.column(col, width=w)
        menu_tree.pack(fill="both", expand=True)

        def load_menu_list(*_):
            q = search_var.get().strip().lower()
            for i in menu_tree.get_children():
                menu_tree.delete(i)
            c = get_db()
            rows = c.execute("SELECT * FROM menu WHERE available=1 ORDER BY category, name").fetchall()
            c.close()
            for r in rows:
                if q and q not in r["name"].lower() and q not in r["category"].lower():
                    continue
                if r["stock_mode"] == "ML":
                    tots_left = int(r["stock_qty"] // r["pour_ml"]) if r["pour_ml"] > 0 else 0
                    stk_txt = f"{tots_left} tots ({int(r['stock_qty'])}ml)"
                else:
                    stk_txt = f"{int(r['stock_qty'])} pcs"
                menu_tree.insert("", "end", values=(r["id"], r["name"], r["routing"], f"{int(r['price']):,}", stk_txt))

        search_var.trace_add("write", load_menu_list)
        load_menu_list()

        note_frame = tk.Frame(left, bg="#f8fafc")
        note_frame.pack(fill="x", pady=6)
        tk.Label(note_frame, text="Prep Note (e.g. No ice / Well done):", bg="#f8fafc", font=("Segoe UI", 9)).pack(side="left")
        note_entry = tk.Entry(note_frame, font=("Segoe UI", 9))
        note_entry.pack(side="left", fill="x", expand=True, padx=6)

        round_lbl = tk.Label(left, text="New Round Queue: 0 items", font=("Segoe UI", 10, "bold"), fg="#0284c7", bg="#f8fafc")
        round_lbl.pack(anchor="w", pady=2)

        def add_to_round():
            sel = menu_tree.selection()
            if not sel:
                return
            mid = menu_tree.item(sel[0])["values"][0]
            c = get_db()
            m = dict(c.execute("SELECT * FROM menu WHERE id=?", (mid,)).fetchone())
            c.close()

            req = m["pour_ml"] if m["stock_mode"] == "ML" else 1
            already_queued = sum(x["qty"] * req for x in pending_round if x["menu_id"] == mid)
            if m["stock_qty"] < (already_queued + req):
                messagebox.showerror("Insufficient Stock", f"Not enough stock remaining for {m['name']}!", parent=win)
                return

            settings = self.get_settings()
            price = m["price"]
            if settings["happy_hour_active"] and m["routing"] == "BAR" and settings["happy_hour_discount"] > 0:
                price = round(price * (1 - settings["happy_hour_discount"] / 100.0))

            note = note_entry.get().strip()
            note_entry.delete(0, "end")

            for existing in pending_round:
                if existing["menu_id"] == mid and existing["note"] == note:
                    existing["qty"] += 1
                    break
            else:
                pending_round.append({
                    "menu_id": mid, "item_name": m["name"], "routing": m["routing"],
                    "qty": 1, "unit_price": price, "note": note,
                    "stock_mode": m["stock_mode"], "pour_ml": m["pour_ml"],
                })

            summary = ", ".join(f"{x['item_name']} x{x['qty']}" for x in pending_round)
            round_lbl.config(text=f"New Round Queue: {summary}")

        tk.Button(left, text="➕ Add Selected Item to Round", bg="#0284c7", fg="white", font=("Segoe UI", 10, "bold"), command=add_to_round).pack(fill="x", pady=4)
                right = tk.Frame(win, bg="#ffffff", bd=1, relief="solid", width=500)
        right.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        tk.Label(right, text=f"2. Running Tab Ledger — {tab['table_name']}", font=("Segoe UI", 11, "bold"), bg="#ffffff").pack(anchor="w", padx=10, pady=6)

        tab_tree = ttk.Treeview(right, columns=("ID", "Item", "Qty", "Total", "Status"), show="headings", height=12)
        for col, w in [("ID", 35), ("Item", 190), ("Qty", 45), ("Total", 90), ("Status", 85)]:
            tab_tree.heading(col, text=col)
            tab_tree.column(col, width=w)
        tab_tree.pack(fill="both", expand=True, padx=10)

        totals_lbl = tk.Label(right, text="", font=("Segoe UI", 11, "bold"), fg="#0f172a", bg="#f1f5f9", justify="right", padx=10, pady=8)
        totals_lbl.pack(fill="x", padx=10, pady=6)

        def recalculate_and_reload():
            c = get_db()
            settings = self.get_settings()
            items = c.execute("SELECT * FROM tab_items WHERE tab_id=? ORDER BY id", (tab["id"],)).fetchall()
            sub = sum(i["line_total"] for i in items if i["prep_status"] != "VOIDED")
            curr_tab = dict(c.execute("SELECT * FROM tabs WHERE id=?", (tab["id"],)).fetchone())
            disc = curr_tab["discount_amount"]
            net = max(0.0, sub - disc)
            vat = round(net * (settings["vat_percent"] / 100.0))
            srv = round(net * (settings["service_charge"] / 100.0))
            grand = net + vat + srv
            c.execute("UPDATE tabs SET subtotal=?, vat_amount=?, service_amount=?, grand_total=? WHERE id=?", (sub, vat, srv, grand, tab["id"]))
            c.commit()
            c.close()

            for row_id in tab_tree.get_children():
                tab_tree.delete(row_id)
            for i in items:
                tab_tree.insert("", "end", values=(i["id"], i["item_name"], i["qty"], f"{int(i['line_total']):,}", i["prep_status"]))
            totals_lbl.config(text=f"Subtotal: UGX {int(sub):,} | Disc: {int(disc):,} | VAT+Srv: {int(vat+srv):,}\nGRAND TOTAL DUE: UGX {int(grand):,}")
            self.refresh_floor()
            self.refresh_queues()

        recalculate_and_reload()

        def send_round_kot_bot():
            if not pending_round:
                messagebox.showinfo("Empty Queue", "Add items on the left first before sending.", parent=win)
                return
            c = get_db()
            ts = now_str()
            for item in pending_round:
                c.execute(
                    "INSERT INTO tab_items (tab_id, menu_id, item_name, routing, qty, unit_price, line_total, note, prep_status, added_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)",
                    (tab["id"], item["menu_id"], item["item_name"], item["routing"], item["qty"], item["unit_price"], item["qty"] * item["unit_price"], item["note"], self.current_user["name"], ts),
                )
                deduct = item["qty"] * item["pour_ml"] if item["stock_mode"] == "ML" else item["qty"]
                c.execute("UPDATE menu SET stock_qty = MAX(0, stock_qty - ?), updated_at=? WHERE id=?", (deduct, ts, item["menu_id"]))
            c.commit()
            c.close()

            tickets = build_kot_bot_tickets(self.get_settings(), tab["tab_code"], tab["table_name"], self.current_user["name"], pending_round)
            log_activity(self.current_user["name"], self.current_user["role"], f"Sent round on {tab['tab_code']} ({len(pending_round)} lines)")
            pending_round.clear()
            round_lbl.config(text="New Round Queue: 0 items")
            load_menu_list()
            recalculate_and_reload()
            messagebox.showinfo("Sent to Kitchen / Bar", "\n".join(f"• {lbl}: {st}" for lbl, _, st in tickets) or "Order saved.", parent=win)

        def void_selected_item():
            sel = tab_tree.selection()
            if not sel or tab_tree.item(sel[0])["values"][4] == "VOIDED":
                return
            item_id = tab_tree.item(sel[0])["values"][0]
            mgr = self.verify_manager_pin(f"Void item #{item_id} on {tab['tab_code']}")
            if not mgr:
                return
            reason = simpledialog.askstring("Void Reason", "Reason for voiding:", parent=win) or "No reason"
            c = get_db()
            it = dict(c.execute("SELECT * FROM tab_items WHERE id=?", (item_id,)).fetchone())
            m = dict(c.execute("SELECT * FROM menu WHERE id=?", (it["menu_id"],)).fetchone())
            restore = it["qty"] * m["pour_ml"] if m["stock_mode"] == "ML" else it["qty"]
            c.execute("UPDATE menu SET stock_qty = stock_qty + ? WHERE id=?", (restore, m["id"]))
            c.execute("UPDATE tab_items SET prep_status='VOIDED', voided_by=?, void_reason=? WHERE id=?", (mgr, reason, item_id))
            c.commit()
            c.close()
            log_activity(mgr, "Manager", f"VOIDED {it['item_name']} x{it['qty']} on {tab['tab_code']} ({reason})", is_alert=1)
            load_menu_list()
            recalculate_and_reload()

        def apply_discount():
            mgr = self.verify_manager_pin(f"Apply discount to {tab['tab_code']}")
            if not mgr:
                return
            amt = simpledialog.askfloat("Discount (UGX)", "Enter discount amount in UGX:", parent=win, minvalue=0)
            if amt is not None:
                c = get_db()
                c.execute("UPDATE tabs SET discount_amount=? WHERE id=?", (amt, tab["id"]))
                c.commit()
                c.close()
                log_activity(mgr, "Manager", f"Applied UGX {int(amt):,} discount on {tab['tab_code']}", is_alert=1)
                recalculate_and_reload()

        def print_proforma():
            c = get_db()
            curr_tab = dict(c.execute("SELECT * FROM tabs WHERE id=?", (tab["id"],)).fetchone())
            items = [dict(r) for r in c.execute("SELECT * FROM tab_items WHERE tab_id=?", (tab["id"],)).fetchall()]
            c.close()
            bill = build_customer_bill(self.get_settings(), curr_tab, items, is_final_receipt=False)
            _, status = dispatch_to_printer(bill, self.get_settings().get("cashier_printer", ""), f"BILL_{tab['tab_code']}")
            messagebox.showinfo("Proforma Bill", f"{status}\n\n{bill}", parent=win)
                def settle_and_close_tab():
            if pending_round:
                messagebox.showwarning("Unsent Items", "Send or clear your pending round queue before settling.", parent=win)
                return
            c = get_db()
            curr_tab = dict(c.execute("SELECT * FROM tabs WHERE id=?", (tab["id"],)).fetchone())
            c.close()
            due = int(curr_tab["grand_total"])

            pay_win = tk.Toplevel(win)
            pay_win.title(f"Settle Tab — Due: UGX {due:,}")
            pay_win.geometry("400x340")
            pay_win.grab_set()

            tk.Label(pay_win, text=f"TOTAL DUE: UGX {due:,}", font=("Segoe UI", 14, "bold"), fg="#16a34a").pack(pady=10)
            fields = {}
            for key, lbl, default in [("cash", "Cash (UGX):", str(due)), ("mtn", "MTN MoMo (UGX):", "0"), ("airtel", "Airtel Money (UGX):", "0"), ("card", "Card / VIP Tab (UGX):", "0")]:
                f = tk.Frame(pay_win)
                f.pack(fill="x", padx=24, pady=4)
                tk.Label(f, text=lbl, width=20, anchor="w", font=("Segoe UI", 10)).pack(side="left")
                e = tk.Entry(f, font=("Segoe UI", 10, "bold"), justify="right")
                e.insert(0, default)
                e.pack(side="right", expand=True, fill="x")
                fields[key] = e

            def confirm_payment():
                try:
                    p_cash, p_mtn, p_air, p_card = [float(fields[k].get() or 0) for k in ("cash", "mtn", "airtel", "card")]
                except ValueError:
                    messagebox.showerror("Error", "Enter valid numeric amounts.", parent=pay_win)
                    return
                paid_total = p_cash + p_mtn + p_air + p_card
                if paid_total < due:
                    messagebox.showerror("Underpayment", f"Paid UGX {int(paid_total):,} is less than UGX {due:,} due.", parent=pay_win)
                    return

                change = paid_total - due
                conn2 = get_db()
                conn2.execute(
                    "UPDATE tabs SET status='CLOSED', paid_cash=?, paid_mtn_momo=?, paid_airtel=?, paid_card_vip=?, settled_by=?, closed_at=? WHERE id=?",
                    (max(0.0, p_cash - change), p_mtn, p_air, p_card, self.current_user["name"], now_str(), tab["id"]),
                )
                conn2.execute("UPDATE tables SET status='Free' WHERE id=?", (tab["table_id"],))
                final_tab = dict(conn2.execute("SELECT * FROM tabs WHERE id=?", (tab["id"],)).fetchone())
                final_items = [dict(r) for r in conn2.execute("SELECT * FROM tab_items WHERE tab_id=?", (tab["id"],)).fetchall()]
                conn2.commit()
                conn2.close()

                receipt = build_customer_bill(self.get_settings(), final_tab, final_items, is_final_receipt=True)
                dispatch_to_printer(receipt, self.get_settings().get("cashier_printer", ""), f"RCPT_{tab['tab_code']}")
                log_activity(self.current_user["name"], self.current_user["role"], f"Settled {tab['tab_code']} (UGX {due:,})")
                messagebox.showinfo("Tab Closed", f"Payment Complete! Change Due: UGX {int(change):,}\n\n{receipt}", parent=pay_win)
                pay_win.destroy()
                win.destroy()
                self.refresh_all()

            tk.Button(pay_win, text="✅ Complete Payment & Print Receipt", bg="#16a34a", fg="white", font=("Segoe UI", 11, "bold"), command=confirm_payment).pack(pady=16, ipadx=12, ipady=6)

        btn_grid = tk.Frame(right, bg="#ffffff")
        btn_grid.pack(fill="x", padx=10, pady=8)
        tk.Button(btn_grid, text="📤 Send Round (KOT/BOT)", bg="#0f172a", fg="white", font=("Segoe UI", 10, "bold"), command=send_round_kot_bot).grid(row=0, column=0, padx=3, pady=3, sticky="ew")
        tk.Button(btn_grid, text="🧾 Print Guest Bill", bg="#0284c7", fg="white", font=("Segoe UI", 10, "bold"), command=print_proforma).grid(row=0, column=1, padx=3, pady=3, sticky="ew")
        tk.Button(btn_grid, text="🏷️ Manager Discount", bg="#d97706", fg="white", font=("Segoe UI", 9, "bold"), command=apply_discount).grid(row=1, column=0, padx=3, pady=3, sticky="ew")
        tk.Button(btn_grid, text="🚫 Void Item (Mgr PIN)", bg="#dc2626", fg="white", font=("Segoe UI", 9, "bold"), command=void_selected_item).grid(row=1, column=1, padx=3, pady=3, sticky="ew")
        tk.Button(btn_grid, text="💳 SETTLE & CLOSE TAB", bg="#16a34a", fg="white", font=("Segoe UI", 11, "bold"), command=settle_and_close_tab).grid(row=2, column=0, columnspan=2, padx=3, pady=6, sticky="ew")
        btn_grid.grid_columnconfigure(0, weight=1)
        btn_grid.grid_columnconfigure(1, weight=1)

    def build_queues_tab(self):
        paned = tk.Frame(self.tab_queues, bg="#f1f5f9")
        paned.pack(fill="both", expand=True, padx=12, pady=10)

        k_frame = tk.LabelFrame(paned, text="👨‍🍳 KITCHEN ORDER TICKETS (KOT)", font=("Segoe UI", 11, "bold"), bg="#ffffff")
        k_frame.pack(side="left", fill="both", expand=True, padx=6)
        self.kot_tree = ttk.Treeview(k_frame, columns=("ID", "Table", "Item", "Qty", "Note", "Time"), show="headings")
        for c, w in [("ID", 40), ("Table", 100), ("Item", 170), ("Qty", 45), ("Note", 120), ("Time", 70)]:
            self.kot_tree.heading(c, text=c)
            self.kot_tree.column(c, width=w)
        self.kot_tree.pack(fill="both", expand=True, padx=6, pady=6)
        tk.Button(k_frame, text="✅ Mark Food Ready / Served", bg="#16a34a", fg="white", font=("Segoe UI", 10, "bold"), command=lambda: self.mark_queue_ready(self.kot_tree)).pack(fill="x", padx=6, pady=6)

        b_frame = tk.LabelFrame(paned, text="🍹 BAR ORDER TICKETS (BOT)", font=("Segoe UI", 11, "bold"), bg="#ffffff")
        b_frame.pack(side="right", fill="both", expand=True, padx=6)
        self.bot_tree = ttk.Treeview(b_frame, columns=("ID", "Table", "Item", "Qty", "Note", "Time"), show="headings")
        for c, w in [("ID", 40), ("Table", 100), ("Item", 170), ("Qty", 45), ("Note", 120), ("Time", 70)]:
            self.bot_tree.heading(c, text=c)
            self.bot_tree.column(c, width=w)
        self.bot_tree.pack(fill="both", expand=True, padx=6, pady=6)
        tk.Button(b_frame, text="✅ Mark Drinks Served", bg="#0284c7", fg="white", font=("Segoe UI", 10, "bold"), command=lambda: self.mark_queue_ready(self.bot_tree)).pack(fill="x", padx=6, pady=6)

    def refresh_queues(self):
        for tree, route in [(self.kot_tree, "KITCHEN"), (self.bot_tree, "BAR")]:
            for i in tree.get_children():
                tree.delete(i)
            conn = get_db()
            rows = conn.execute("SELECT ti.id, t.table_name, ti.item_name, ti.qty, ti.note, ti.created_at FROM tab_items ti JOIN tabs t ON ti.tab_id = t.id WHERE ti.routing=? AND ti.prep_status='PENDING' ORDER BY ti.id", (route,)).fetchall()
            conn.close()
            for r in rows:
                tree.insert("", "end", values=(r["id"], r["table_name"], r["item_name"], r["qty"], r["note"], r["created_at"][-8:-3]))

    def mark_queue_ready(self, tree):
        sel = tree.selection()
        if sel:
            conn = get_db()
            conn.execute("UPDATE tab_items SET prep_status='SERVED' WHERE id=?", (tree.item(sel[0])["values"][0],))
            conn.commit()
            conn.close()
            self.refresh_queues()
    def build_menu_tab(self):
        top = tk.Frame(self.tab_menu, bg="#f1f5f9")
        top.pack(fill="x", padx=12, pady=8)
        tk.Label(top, text="Menu, Bar Tot/Bottle Inventory & Routing", font=("Segoe UI", 12, "bold"), bg="#f1f5f9").pack(side="left")

        self.menu_admin_tree = ttk.Treeview(self.tab_menu, columns=("ID", "Name", "Category", "Route", "Price", "Mode", "Stock", "Pour"), show="headings")
        for c, w in [("ID", 45), ("Name", 220), ("Category", 120), ("Route", 90), ("Price", 100), ("Mode", 80), ("Stock", 150), ("Pour", 80)]:
            self.menu_admin_tree.heading(c, text=c)
            self.menu_admin_tree.column(c, width=w)
        self.menu_admin_tree.pack(fill="both", expand=True, padx=12, pady=4)

        btns = tk.Frame(self.tab_menu, bg="#f1f5f9")
        btns.pack(pady=8)
        tk.Button(btns, text="➕ Add Menu / Spirit Item", bg="#16a34a", fg="white", font=("Segoe UI", 10, "bold"), command=self.add_menu_item).pack(side="left", padx=6)
        tk.Button(btns, text="📦 Restock (Units or Bottles)", bg="#0284c7", fg="white", font=("Segoe UI", 10, "bold"), command=self.restock_menu_item).pack(side="left", padx=6)
        tk.Button(btns, text="🗑️ Delete Item", bg="#dc2626", fg="white", font=("Segoe UI", 10, "bold"), command=self.delete_menu_item).pack(side="left", padx=6)

    def refresh_menu_admin(self):
        for i in self.menu_admin_tree.get_children():
            self.menu_admin_tree.delete(i)
        conn = get_db()
        rows = conn.execute("SELECT * FROM menu WHERE available=1 ORDER BY category, name").fetchall()
        conn.close()
        for r in rows:
            if r["stock_mode"] == "ML":
                bottles = r["stock_qty"] / r["bottle_size_ml"] if r["bottle_size_ml"] > 0 else 0
                tots = int(r["stock_qty"] // r["pour_ml"]) if r["pour_ml"] > 0 else 0
                stk, pour = f"{bottles:.1f} btls ({tots} tots)", f"{int(r['pour_ml'])} ml"
            else:
                stk, pour = f"{int(r['stock_qty'])} units", "-"
            self.menu_admin_tree.insert("", "end", values=(r["id"], r["name"], r["category"], r["routing"], f"{int(r['price']):,}", r["stock_mode"], stk, pour))

    def add_menu_item(self):
        if not self.verify_manager_pin("Add new Menu/Bar item"):
            return
        win = tk.Toplevel(self.root)
        win.title("Add Menu / Bar Item")
        win.geometry("420x380")
        win.grab_set()
        entries = {}
        for key, lbl, default in [
            ("name", "Item Name:", ""), ("category", "Category (Food/Beers/Spirits):", "Food"),
            ("routing", "Routing (KITCHEN or BAR):", "KITCHEN"), ("price", "Selling Price (UGX):", "10000"),
            ("cost", "Buying Cost (UGX):", "5000"), ("mode", "Stock Mode (UNIT or ML):", "UNIT"),
            ("qty", "Initial Stock (Units or Bottles):", "20"), ("bottle_ml", "Bottle Size ml (if ML):", "750"),
            ("pour_ml", "Tot Pour ml (if ML):", "30"),
        ]:
            f = tk.Frame(win)
            f.pack(fill="x", padx=20, pady=3)
            tk.Label(f, text=lbl, width=25, anchor="w").pack(side="left")
            e = tk.Entry(f)
            e.insert(0, default)
            e.pack(side="right", fill="x", expand=True)
            entries[key] = e

        def save():
            try:
                mode, route = entries["mode"].get().strip().upper(), entries["routing"].get().strip().upper()
                qty, b_ml, p_ml = float(entries["qty"].get()), float(entries["bottle_ml"].get() or 750), float(entries["pour_ml"].get() or 30)
                conn = get_db()
                conn.execute(
                    "INSERT INTO menu (name, category, routing, price, cost, stock_mode, stock_qty, bottle_size_ml, pour_ml, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (entries["name"].get().strip(), entries["category"].get().strip(), route if route in ("KITCHEN", "BAR") else "KITCHEN", float(entries["price"].get()), float(entries["cost"].get() or 0), mode if mode in ("UNIT", "ML") else "UNIT", qty * b_ml if mode == "ML" else qty, b_ml, p_ml, now_str()),
                )
                conn.commit()
                conn.close()
                win.destroy()
                self.refresh_menu_admin()
            except Exception as ex:
                messagebox.showerror("Invalid Input", str(ex), parent=win)

        tk.Button(win, text="💾 Save Item", bg="#16a34a", fg="white", font=("Segoe UI", 10, "bold"), command=save).pack(pady=12)

    def restock_menu_item(self):
        sel = self.menu_admin_tree.selection()
        if not sel:
            return
        mid = self.menu_admin_tree.item(sel[0])["values"][0]
        conn = get_db()
        item = dict(conn.execute("SELECT * FROM menu WHERE id=?", (mid,)).fetchone())
        prompt = f"How many FULL BOTTLES ({int(item['bottle_size_ml'])}ml each) to add to {item['name']}?" if item["stock_mode"] == "ML" else f"How many UNITS to add to {item['name']}?"
        qty = simpledialog.askfloat("Restock", prompt, parent=self.root, minvalue=0.1)
        if qty:
            add_val = qty * item["bottle_size_ml"] if item["stock_mode"] == "ML" else qty
            conn.execute("UPDATE menu SET stock_qty = stock_qty + ?, updated_at=? WHERE id=?", (add_val, now_str(), mid))
            conn.commit()
            log_activity(self.current_user["name"], self.current_user["role"], f"Restocked {item['name']} (+{qty})")
        conn.close()
        self.refresh_menu_admin()

    def delete_menu_item(self):
        sel = self.menu_admin_tree.selection()
        if sel and self.verify_manager_pin("Delete menu item"):
            conn = get_db()
            conn.execute("UPDATE menu SET available=0 WHERE id=?", (self.menu_admin_tree.item(sel[0])["values"][0],))
            conn.commit()
            conn.close()
            self.refresh_menu_admin()

    def build_audit_tab(self):
        tk.Label(self.tab_audit, text="Shift Handover — Blind Bar & Bottle Stock Count (Flags Shrinkage Immediately)", font=("Segoe UI", 12, "bold"), bg="#f1f5f9").pack(pady=10)
        self.audit_tree = ttk.Treeview(self.tab_audit, columns=("Date", "Staff", "Item", "Expected", "Physical", "Variance", "Loss UGX"), show="headings")
        for c, w in [("Date", 130), ("Staff", 120), ("Item", 180), ("Expected", 100), ("Physical", 100), ("Variance", 90), ("Loss UGX", 110)]:
            self.audit_tree.heading(c, text=c)
            self.audit_tree.column(c, width=w)
        self.audit_tree.pack(fill="both", expand=True, padx=12, pady=6)
        tk.Button(self.tab_audit, text="📋 Start Blind Bar Stock Count Now", bg="#0f172a", fg="white", font=("Segoe UI", 11, "bold"), command=self.run_blind_bar_audit).pack(pady=10, ipadx=14, ipady=4)

    def refresh_audit_tab(self):
        for i in self.audit_tree.get_children():
            self.audit_tree.delete(i)
        conn = get_db()
        rows = conn.execute("SELECT * FROM shift_audits ORDER BY id DESC LIMIT 100").fetchall()
        conn.close()
        for r in rows:
            self.audit_tree.insert("", "end", values=(r["created_at"], r["staff_name"], r["item_name"], f"{r['expected_qty']:.1f}", f"{r['physical_qty']:.1f}", f"{r['variance']:+.1f}", f"{int(r['variance_value']):,}"))

    def run_blind_bar_audit(self):
        conn = get_db()
        bar_items = [dict(r) for r in conn.execute("SELECT * FROM menu WHERE routing='BAR' AND available=1").fetchall()]
        today, ts = datetime.date.today().isoformat(), now_str()
        for item in bar_items:
            unit_lbl = f"bottles (each {int(item['bottle_size_ml'])}ml, e.g. 2.5)" if item["stock_mode"] == "ML" else "bottles/cans"
            phys = simpledialog.askfloat("Blind Bar Count", f"Physical count of {item['name']} in {unit_lbl}:\n(Cancel to stop)", parent=self.root, minvalue=0)
            if phys is None:
                break
            expected = (item["stock_qty"] / item["bottle_size_ml"]) if item["stock_mode"] == "ML" else item["stock_qty"]
            var = phys - expected
            var_val = var * item["price"] if item["stock_mode"] == "UNIT" else var * (item["bottle_size_ml"] / item["pour_ml"]) * item["price"]
            conn.execute("INSERT INTO shift_audits (shift_date, staff_name, item_name, expected_qty, physical_qty, variance, variance_value, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (today, self.current_user["name"], item["name"], expected, phys, var, var_val, ts))
            if var < -0.1:
                log_activity(self.current_user["name"], self.current_user["role"], f"STOCK SHORTAGE: {item['name']} variance {var:+.1f} (UGX {int(var_val):,})", is_alert=1)
        conn.commit()
        conn.close()
        self.refresh_audit_tab()
        messagebox.showinfo("Audit Saved", "Shift bar count recorded.")
                def build_reports_tab(self):
        self.z_summary_lbl = tk.Label(self.tab_reports, text="", font=("Consolas", 11, "bold"), bg="#0f172a", fg="#38bdf8", justify="left", padx=16, pady=12)
        self.z_summary_lbl.pack(fill="x", padx=12, pady=10)
        tk.Label(self.tab_reports, text="Security & Anti-Theft Audit Trail (Voids, Discounts, Shortages)", font=("Segoe UI", 10, "bold"), bg="#f1f5f9").pack(anchor="w", padx=12)
        self.alerts_list = tk.Listbox(self.tab_reports, font=("Consolas", 10), height=14)
        self.alerts_list.pack(fill="both", expand=True, padx=12, pady=6)

    def refresh_reports(self):
        today = datetime.date.today().isoformat()
        conn = get_db()
        closed = conn.execute("SELECT * FROM tabs WHERE status='CLOSED' AND closed_at LIKE ?", (today + "%",)).fetchall()
        open_tabs = conn.execute("SELECT * FROM tabs WHERE status='OPEN'").fetchall()
        logs = conn.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT 80").fetchall()
        conn.close()

        tot_sales = sum(r["grand_total"] for r in closed)
        tot_cash, tot_mtn = sum(r["paid_cash"] for r in closed), sum(r["paid_mtn_momo"] for r in closed)
        tot_airtel, tot_card = sum(r["paid_airtel"] for r in closed), sum(r["paid_card_vip"] for r in closed)
        open_val = sum(r["grand_total"] for r in open_tabs)

        self.z_summary_lbl.config(
            text=(
                f"DAILY Z-REPORT ({today})  |  Closed Tabs: {len(closed)}  |  Active Open Tabs: {len(open_tabs)} (UGX {int(open_val):,})\n"
                f"TOTAL COLLECTED: UGX {int(tot_sales):,}  -->  Cash: {int(tot_cash):,} | MTN MoMo: {int(tot_mtn):,} | Airtel: {int(tot_airtel):,} | Card/VIP: {int(tot_card):,}"
            )
        )
        self.alerts_list.delete(0, "end")
        for l in logs:
            prefix = "🚨 [ALERT] " if l["is_alert"] else "   [INFO]  "
            self.alerts_list.insert("end", f"{prefix}{l['created_at']} | {l['user_name']} ({l['role']}): {l['action']}")

    def build_settings_tab(self):
        container = tk.Frame(self.tab_settings, bg="#f1f5f9")
        container.pack(fill="both", expand=True, padx=16, pady=10)
        left = tk.LabelFrame(container, text="Business & Thermal Printer Setup", font=("Segoe UI", 10, "bold"), bg="#ffffff", padx=12, pady=10)
        left.pack(side="left", fill="both", expand=True, padx=6)

        s = self.get_settings()
        self.set_entries = {}
        for k, lbl in [
            ("business_name", "Business Name:"), ("phone", "Phone Number:"), ("location", "Location:"),
            ("tin", "URA TIN:"), ("vat_percent", "VAT %:"), ("service_charge", "Service Charge %:"),
            ("happy_hour_discount", "Happy Hour Bar Discount %:"), ("kitchen_printer", "Kitchen Printer:"),
            ("bar_printer", "Bar Printer:"), ("cashier_printer", "Cashier Printer:"), ("receipt_footer", "Receipt Footer:"),
        ]:
            row = tk.Frame(left, bg="#ffffff")
            row.pack(fill="x", pady=3)
            tk.Label(row, text=lbl, width=28, anchor="w", bg="#ffffff").pack(side="left")
            e = tk.Entry(row)
            e.insert(0, str(s.get(k, "")))
            e.pack(side="right", fill="x", expand=True)
            self.set_entries[k] = e

        def save_settings():
            if not self.verify_manager_pin("Update business settings"):
                return
            conn = get_db()
            conn.execute(
                "UPDATE settings SET business_name=?, phone=?, location=?, tin=?, vat_percent=?, service_charge=?, happy_hour_discount=?, kitchen_printer=?, bar_printer=?, cashier_printer=?, receipt_footer=? WHERE id=1",
                (
                    self.set_entries["business_name"].get().strip(), self.set_entries["phone"].get().strip(),
                    self.set_entries["location"].get().strip(), self.set_entries["tin"].get().strip(),
                    float(self.set_entries["vat_percent"].get() or 0), float(self.set_entries["service_charge"].get() or 0),
                    float(self.set_entries["happy_hour_discount"].get() or 0), self.set_entries["kitchen_printer"].get().strip(),
                    self.set_entries["bar_printer"].get().strip(), self.set_entries["cashier_printer"].get().strip(),
                    self.set_entries["receipt_footer"].get().strip(),
                ),
            )
            conn.commit()
            conn.close()
            self.brand_lbl.config(text=f"🍽️ GomaRestro PRO  |  {self.set_entries['business_name'].get().strip()}")
            messagebox.showinfo("Saved", "Settings updated!")

        tk.Button(left, text="💾 Save Settings", bg="#16a34a", fg="white", font=("Segoe UI", 10, "bold"), command=save_settings).pack(pady=10, fill="x")

        right = tk.LabelFrame(container, text="Staff Accounts & Backups", font=("Segoe UI", 10, "bold"), bg="#ffffff", padx=12, pady=10)
        right.pack(side="right", fill="both", expand=True, padx=6)
        self.staff_tree = ttk.Treeview(right, columns=("ID", "Name", "Role", "PIN"), show="headings", height=8)
        for c, w in [("ID", 40), ("Name", 150), ("Role", 100), ("PIN", 80)]:
            self.staff_tree.heading(c, text=c)
            self.staff_tree.column(c, width=w)
        self.staff_tree.pack(fill="x", pady=4)

        s_btns = tk.Frame(right, bg="#ffffff")
        s_btns.pack(fill="x", pady=4)
        tk.Button(s_btns, text="➕ Add Staff PIN", bg="#0284c7", fg="white", command=self.add_staff_user).pack(side="left", padx=4)
        tk.Button(s_btns, text="🗑️ Deactivate Staff", bg="#dc2626", fg="white", command=self.remove_staff_user).pack(side="left", padx=4)
        tk.Button(right, text="💾 Backup Database Now", bg="#0f172a", fg="white", font=("Segoe UI", 10, "bold"), command=lambda: messagebox.showinfo("Backup", self.backup_now())).pack(fill="x", pady=(18, 4))
        tk.Button(right, text="🔌 Export Backup to USB Flash", bg="#d97706", fg="white", font=("Segoe UI", 10, "bold"), command=self.export_backup_flash).pack(fill="x", pady=4)

    def refresh_staff(self):
        for i in self.staff_tree.get_children():
            self.staff_tree.delete(i)
        conn = get_db()
        rows = conn.execute("SELECT id, name, role, pin FROM users WHERE active=1").fetchall()
        conn.close()
        for r in rows:
            masked = "****" if self.current_user and self.current_user["role"] != "Admin" else r["pin"]
            self.staff_tree.insert("", "end", values=(r["id"], r["name"], r["role"], masked))

    def add_staff_user(self):
        if not self.verify_manager_pin("Add new staff member"):
            return
        name = simpledialog.askstring("Staff Name", "Full Name:", parent=self.root)
        if not name:
            return
        role = simpledialog.askstring("Role", "Role (Admin, Manager, Cashier, Waiter, Bartender):", parent=self.root) or "Waiter"
        pin = simpledialog.askstring("PIN", "4-to-6 Digit Login PIN:", parent=self.root)
        if pin:
            try:
                conn = get_db()
                conn.execute("INSERT INTO users (name, role, pin) VALUES (?, ?, ?)", (name.strip(), role.strip(), pin.strip()))
                conn.commit()
                conn.close()
                self.refresh_staff()
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def remove_staff_user(self):
        sel = self.staff_tree.selection()
        if sel and self.verify_manager_pin("Deactivate staff user"):
            conn = get_db()
            conn.execute("UPDATE users SET active=0 WHERE id=?", (self.staff_tree.item(sel[0])["values"][0],))
            conn.commit()
            conn.close()
            self.refresh_staff()

    def backup_now(self):
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dst = os.path.join(BACKUP_DIR, f"GomaRestro_Backup_{ts}.db")
        shutil.copy2(DB_PATH, dst)
        for old in sorted(os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR))[:-40]:
            try:
                os.remove(old)
            except Exception:
                pass
        return dst

    def export_backup_flash(self):
        src = self.backup_now()
        folder = filedialog.askdirectory(title="Select USB Flash Drive")
        if folder:
            dst = os.path.join(folder, os.path.basename(src))
            shutil.copy2(src, dst)
            messagebox.showinfo("Exported", f"Backup copied to:\n{dst}")

    def refresh_all(self):
        self.refresh_floor()
        self.refresh_queues()
        self.refresh_menu_admin()
        self.refresh_audit_tab()
        self.refresh_reports()
        self.refresh_staff()


if __name__ == "__main__":
    root = tk.Tk()
    app = GomaRestroApp(root)

    def on_exit():
        try:
            app.backup_now()
        except Exception:
            pass
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_exit)
    root.mainloop()
            
