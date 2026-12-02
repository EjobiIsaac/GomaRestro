import os
import json
import hmac
import uuid
import hashlib
import datetime
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None

# ==============================================================================
# SAVVY SOFT TECHNOLOGIES - GOMARESTRO LICENSE MODULE
# Matches Product Code "RESTRO" in savvy_keygen.html (Option 3)
# ==============================================================================
PRODUCT_CODE = "RESTRO"
TRIAL_DAYS = 14

try:
    from _secret import SECRET
except ImportError:
    SECRET = os.environ.get("MASTER_SECRET", "CHANGE-ME-ON-BUILD")

APP_DATA_DIR = Path(os.getenv("APPDATA") or Path.home()) / "SavvySoft" / PRODUCT_CODE
LICENSE_FILE = APP_DATA_DIR / "license.json"
SEAL_FILE = APP_DATA_DIR / ".seal.dat"


def _ensure_dirs():
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)


def get_machine_id():
    hw_guid = ""
    if winreg:
        try:
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
                0,
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            )
            hw_guid, _ = winreg.QueryValueEx(key, "MachineGuid")
            winreg.CloseKey(key)
        except Exception:
            hw_guid = str(uuid.getnode())
    else:
        hw_guid = str(uuid.getnode())

    raw = f"{hw_guid}|{os.environ.get('COMPUTERNAME', '')}".encode()
    return hashlib.sha256(raw).hexdigest()[:12].upper()


def _expected_key(machine_id, days):
    msg = f"{PRODUCT_CODE}:{machine_id}:{int(days)}".encode()
    sig = hmac.new(SECRET.encode(), msg, hashlib.sha256).hexdigest()[:16].upper()
    return f"SAVVY-{PRODUCT_CODE}-{machine_id}-{int(days)}-{sig}"


def _read_seal():
    try:
        if SEAL_FILE.exists():
            return datetime.date.fromisoformat(SEAL_FILE.read_text().strip())
    except Exception:
        pass
    return None


def _write_seal(d):
    try:
        _ensure_dirs()
        SEAL_FILE.write_text(d.isoformat())
    except Exception:
        pass


def check_license():
    _ensure_dirs()
    today = datetime.date.today()
    mid = get_machine_id()

    last = _read_seal()
    if last and today < last:
        return {
            "status": "tampered",
            "days_left": 0,
            "machine_id": mid,
            "product": PRODUCT_CODE,
            "message": "System date changed backwards. Software locked. Contact SAVVY SOFT.",
        }
    if not last or today > last:
        _write_seal(today)

    if not LICENSE_FILE.exists():
        data = {"first_run": today.isoformat(), "machine_id": mid, "key": None, "days": None, "activated_on": None}
        LICENSE_FILE.write_text(json.dumps(data))
        return {"status": "trial", "days_left": TRIAL_DAYS, "machine_id": mid, "product": PRODUCT_CODE}

    data = json.loads(LICENSE_FILE.read_text())
    mid = data.get("machine_id", mid)

    if data.get("key"):
        days = int(data.get("days", 0))
        if data["key"] == _expected_key(mid, days):
            if 0 < days < 9999 and data.get("activated_on"):
                act_date = datetime.date.fromisoformat(data["activated_on"])
                rem = days - (today - act_date).days
                if rem <= 0:
                    return {"status": "expired", "days_left": 0, "machine_id": mid, "product": PRODUCT_CODE}
                return {"status": "licensed", "days_left": rem, "machine_id": mid, "product": PRODUCT_CODE}
            return {"status": "licensed", "days_left": 9999, "machine_id": mid, "product": PRODUCT_CODE}

    first = datetime.date.fromisoformat(data["first_run"])
    left = TRIAL_DAYS - (today - first).days
    if left <= 0:
        return {"status": "expired", "days_left": 0, "machine_id": mid, "product": PRODUCT_CODE}
    return {"status": "trial", "days_left": left, "machine_id": mid, "product": PRODUCT_CODE}


def activate_key(key):
    try:
        _ensure_dirs()
        clean_key = key.strip().upper().replace(" ", "")
        parts = clean_key.split("-")
        if len(parts) != 5 or parts[0] != "SAVVY" or parts[1] != PRODUCT_CODE:
            return False
        days = int(parts[3])
        mid = get_machine_id()
        if clean_key == _expected_key(mid, days):
            today = datetime.date.today().isoformat()
            data = json.loads(LICENSE_FILE.read_text()) if LICENSE_FILE.exists() else {"first_run": today, "machine_id": mid}
            data["key"] = clean_key
            data["days"] = days
            data["activated_on"] = today
            LICENSE_FILE.write_text(json.dumps(data))
            return True
    except Exception:
        pass
    return False
