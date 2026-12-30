import datetime
import os
import sqlite3
from pathlib import Path
from flask import Flask, jsonify, request

DB_FILE = Path(os.getenv("DB_PATH", "/tmp/waled_control_pro.db"))
ADMIN_KEY = os.getenv("ADMIN_KEY", "WALED-ADMIN-2026")
app = Flask(__name__)


def now_iso() -> str:
    return datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS licenses (
                license_key TEXT PRIMARY KEY,
                plan TEXT NOT NULL,
                max_devices INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'active',
                expires_at TEXT
            );
            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY,
                license_key TEXT,
                model TEXT,
                android_version TEXT,
                ip_address TEXT,
                battery INTEGER,
                device_admin_active INTEGER NOT NULL DEFAULT 0,
                consent_granted INTEGER NOT NULL DEFAULT 0,
                last_seen TEXT NOT NULL
            );
            INSERT OR IGNORE INTO licenses(license_key, plan, max_devices, status, expires_at)
            VALUES ('WALED-TEST-001', 'pro', 5, 'active', '2027-12-31T23:59:59Z');
        """)
        conn.commit()


init_db()


@app.get("/health")
def health():
    return jsonify({"ok": True, "service": "WALED CONTROL PRO"})


@app.post("/licenses/create")
def create_license():
    data = request.get_json(silent=True) or {}
    if data.get("admin_key") != ADMIN_KEY:
        return jsonify({"ok": False, "error": "unauthorized"}), 401
    key = str(data.get("license_key", "")).strip()
    plan = str(data.get("plan", "pro")).strip()
    max_devices = int(data.get("max_devices", 1))
    if not key:
        return jsonify({"ok": False, "error": "missing license_key"}), 400
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO licenses(license_key, plan, max_devices, status)
            VALUES (?, ?, ?, 'active')
            ON CONFLICT(license_key) DO UPDATE SET
                plan = excluded.plan,
                max_devices = excluded.max_devices,
                status = 'active'
            """,
            (key, plan, max_devices),
        )
        conn.commit()
    return jsonify({"ok": True, "license_key": key})


@app.post("/activate")
def activate():
    data = request.get_json(silent=True) or {}
    key = str(data.get("license_key", "")).strip()
    device_id = str(data.get("device_id", "")).strip()
    consent = bool(data.get("consent_granted", False))
    if not key or not device_id:
        return jsonify({"ok": False, "error": "missing license_key or device_id"}), 400
    if not consent:
        return jsonify({"ok": False, "error": "consent required"}), 403

    with get_conn() as conn:
        lic = conn.execute("SELECT * FROM licenses WHERE license_key = ?", (key,)).fetchone()
        if not lic or lic["status"] != "active":
            return jsonify({"ok": False, "error": "invalid or inactive license"}), 403
        existing = conn.execute("SELECT 1 FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        used = conn.execute("SELECT COUNT(*) AS c FROM devices WHERE license_key = ?", (key,)).fetchone()["c"]
        if not existing and used >= lic["max_devices"]:
            return jsonify({"ok": False, "error": "max_devices reached"}), 403
        conn.execute(
            """
            INSERT INTO devices(device_id, license_key, consent_granted, last_seen)
            VALUES (?, ?, 1, ?)
            ON CONFLICT(device_id) DO UPDATE SET
                license_key = excluded.license_key,
                consent_granted = 1,
                last_seen = excluded.last_seen
            """,
            (device_id, key, now_iso()),
        )
        conn.commit()
    return jsonify({"ok": True, "device_id": device_id})


@app.post("/report")
def report():
    data = request.get_json(silent=True) or {}
    device_id = str(data.get("device_id", "")).strip()
    if not device_id:
        return jsonify({"ok": False, "error": "missing device_id"}), 400
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE devices
            SET model = ?, android_version = ?, ip_address = ?, battery = ?,
                device_admin_active = ?, last_seen = ?
            WHERE device_id = ?
            """,
            (
                str(data.get("model", "")),
                str(data.get("android_version", "")),
                str(data.get("ip_address", "")),
                int(data.get("battery", -1)),
                1 if data.get("device_admin_active") else 0,
                now_iso(),
                device_id,
            ),
        )
        conn.commit()
    return jsonify({"ok": True})


@app.get("/devices")
def list_devices():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT device_id, license_key, model, android_version, battery, device_admin_active, last_seen FROM devices"
        ).fetchall()
    return jsonify({"ok": True, "devices": [dict(r) for r in rows]})
