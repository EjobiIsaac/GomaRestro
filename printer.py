import os
import subprocess
import datetime
from database import RECEIPTS_DIR

try:
    import win32print
    import win32api
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False


def _center(text, width=42):
    return text.center(width)


def _line(char="-", width=42):
    return char * width


def _lr(left, right, width=42):
    space = max(1, width - len(str(left)) - len(str(right)))
    return f"{left}{' ' * space}{right}"


def dispatch_to_printer(text_content, printer_name="", filename_prefix="RECEIPT"):
    """Saves receipt to disk and sends to Windows thermal printer if configured."""
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = os.path.join(RECEIPTS_DIR, f"{filename_prefix}_{ts}.txt")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(text_content)

    if HAS_WIN32:
        try:
            target = printer_name.strip() or win32print.GetDefaultPrinter()
            if target:
                hPrinter = win32print.OpenPrinter(target)
                try:
                    hJob = win32print.StartDocPrinter(hPrinter, 1, (filename_prefix, None, "RAW"))
                    win32print.StartPagePrinter(hPrinter)
                    # ESC/POS Init + Text + Feed & Cut
                    raw_bytes = b"\x1b@" + text_content.encode("cp437", errors="replace") + b"\n\n\n\n\x1dV\x00"
                    win32print.WritePrinter(hPrinter, raw_bytes)
                    win32print.EndPagePrinter(hPrinter)
                    win32print.EndDocPrinter(hPrinter)
                finally:
                    win32print.ClosePrinter(hPrinter)
                return True, f"Printed to {target}"
        except Exception as e:
            return False, f"Saved locally (Printer error: {e})"

    return True, f"Saved ticket: {filepath}"


def build_kot_bot_tickets(settings, tab_code, table_name, waiter_name, new_items):
    """
    Splits newly added items into:
      - KOT (Kitchen Order Ticket) for KITCHEN items
      - BOT (Bar Order Ticket) for BAR items
    """
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    kitchen_items = [i for i in new_items if i["routing"] == "KITCHEN"]
    bar_items = [i for i in new_items if i["routing"] == "BAR"]
    results = []

    for label, items, printer_key in [
        ("KITCHEN ORDER TICKET (KOT)", kitchen_items, "kitchen_printer"),
        ("BAR ORDER TICKET (BOT)", bar_items, "bar_printer"),
    ]:
        if not items:
            continue
        lines = [
            _line("="),
            _center(settings["business_name"].upper()),
            _center(f"*** {label} ***"),
            _line("="),
            _lr("Table / Zone:", table_name),
            _lr("Tab Code:", tab_code),
            _lr("Waiter:", waiter_name),
            _lr("Time:", now),
            _line("-"),
            "QTY   ITEM",
            _line("-"),
        ]
        for it in items:
            lines.append(f"{it['qty']:<5} {it['item_name']}")
            if it.get("note"):
                lines.append(f"      >> NOTE: {it['note']}")
        lines.extend([_line("="), ""])
        ticket_txt = "\n".join(lines)
        ok, msg = dispatch_to_printer(
            ticket_txt,
            printer_name=settings.get(printer_key, ""),
            filename_prefix=label.split()[0],
        )
        results.append((label, ticket_txt, msg))

    return results


def build_customer_bill(settings, tab, items, is_final_receipt=False):
    """Generates an 80mm thermal Customer Bill (Interim) or Final Paid Receipt."""
    title = "OFFICIAL TAX RECEIPT" if is_final_receipt else "PROFORMA GUEST BILL"
    lines = [
        _line("="),
        _center(settings["business_name"].upper()),
        _center(settings["location"]),
        _center(f"Tel: {settings['phone']}"),
    ]
    if settings.get("tin"):
        lines.append(_center(f"TIN: {settings['tin']}"))
    lines.extend([
        _line("="),
        _center(title),
        _line("-"),
        _lr("Tab #:", tab["tab_code"]),
        _lr("Table:", tab["table_name"]),
        _lr("Guest:", tab["customer_name"]),
        _lr("Served By:", tab["waiter_name"]),
        _lr("Date:", tab["closed_at"] if is_final_receipt else tab["opened_at"]),
        _line("-"),
        _lr("ITEM x QTY", "AMOUNT (UGX)"),
        _line("-"),
    ])

    for it in items:
        if it["prep_status"] == "VOIDED":
            continue
        left = f"{it['item_name']} x{it['qty']}"
        right = f"{int(it['line_total']):,}"
        lines.append(_lr(left[:28], right))

    lines.append(_line("-"))
    lines.append(_lr("Subtotal:", f"{int(tab['subtotal']):,}"))
    if tab["discount_amount"] > 0:
        lines.append(_lr("Discount:", f"-{int(tab['discount_amount']):,}"))
    if tab["vat_amount"] > 0:
        lines.append(_lr(f"VAT ({settings['vat_percent']}%):", f"{int(tab['vat_amount']):,}"))
    if tab["service_amount"] > 0:
        lines.append(_lr(f"Service ({settings['service_charge']}%):", f"{int(tab['service_amount']):,}"))

    lines.append(_line("="))
    lines.append(_lr("GRAND TOTAL:", f"UGX {int(tab['grand_total']):,}"))
    lines.append(_line("="))

    if is_final_receipt:
        if tab["paid_cash"] > 0:
            lines.append(_lr("Paid Cash:", f"{int(tab['paid_cash']):,}"))
        if tab["paid_mtn_momo"] > 0:
            lines.append(_lr("Paid MTN MoMo:", f"{int(tab['paid_mtn_momo']):,}"))
        if tab["paid_airtel"] > 0:
            lines.append(_lr("Paid Airtel Money:", f"{int(tab['paid_airtel']):,}"))
        if tab["paid_card_vip"] > 0:
            lines.append(_lr("Paid Card / VIP:", f"{int(tab['paid_card_vip']):,}"))
        lines.append(_lr("Cashier:", tab["settled_by"]))
        lines.append(_line("-"))

    lines.extend([
        _center(settings["receipt_footer"]),
        _center("Powered by Savvy Soft Technologies"),
        _center("0770 960 837 / 0702 788 215"),
        "",
    ])
    return "\n".join(lines)
  
