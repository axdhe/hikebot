import re
import secrets
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "hikebot.db"
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
MAX_CONTACTS = 3
PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def normalize_phone_number(phone):
    digits = re.sub(r"[^\d+]", "", phone.strip())
    if digits.startswith("00"):
        digits = f"+{digits[2:]}"
    elif not digits.startswith("+"):
        digits = f"+{digits}"

    if not PHONE_PATTERN.match(digits):
        return None
    return digits


def init_db():
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS link_codes (
                code TEXT PRIMARY KEY,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                used_at TEXT,
                linked_phone TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS linked_numbers (
                phone TEXT PRIMARY KEY,
                linked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                code TEXT NOT NULL,
                FOREIGN KEY(code) REFERENCES link_codes(code)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS emergency_contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_phone TEXT NOT NULL,
                contact_phone TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(owner_phone, contact_phone)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sos_pending (
                owner_phone TEXT PRIMARY KEY,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def generate_link_code():
    with get_connection() as conn:
        while True:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            exists = conn.execute(
                "SELECT 1 FROM link_codes WHERE code = ?",
                (code,),
            ).fetchone()
            if not exists:
                conn.execute("INSERT INTO link_codes (code) VALUES (?)", (code,))
                return code


def link_phone(phone, code):
    normalized_code = code.strip().upper()

    with get_connection() as conn:
        existing_link = conn.execute(
            "SELECT code FROM linked_numbers WHERE phone = ?",
            (phone,),
        ).fetchone()
        if existing_link:
            return {"error": "This number is already linked."}

        code_row = conn.execute(
            "SELECT code, used_at FROM link_codes WHERE code = ?",
            (normalized_code,),
        ).fetchone()
        if not code_row:
            return {"error": "Invalid linking code."}
        if code_row["used_at"] is not None:
            return {"error": "That linking code has already been used."}

        conn.execute(
            "INSERT INTO linked_numbers (phone, code) VALUES (?, ?)",
            (phone, normalized_code),
        )
        conn.execute(
            "UPDATE link_codes SET used_at = CURRENT_TIMESTAMP, linked_phone = ? WHERE code = ?",
            (phone, normalized_code),
        )
        return {"phone": phone, "code": normalized_code}


def is_linked(phone):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM linked_numbers WHERE phone = ?",
            (phone,),
        ).fetchone()
        return row is not None


def unlink_phone(phone):
    with get_connection() as conn:
        link_row = conn.execute(
            "SELECT code FROM linked_numbers WHERE phone = ?",
            (phone,),
        ).fetchone()
        if not link_row:
            return {"error": "This number is not linked."}

        conn.execute("DELETE FROM linked_numbers WHERE phone = ?", (phone,))
        conn.execute("DELETE FROM emergency_contacts WHERE owner_phone = ?", (phone,))
        conn.execute("DELETE FROM sos_pending WHERE owner_phone = ?", (phone,))
        conn.execute(
            "UPDATE link_codes SET used_at = NULL, linked_phone = NULL WHERE code = ?",
            (link_row["code"],),
        )
        return {"phone": phone, "code": link_row["code"]}


def unlink_code(code):
    normalized_code = code.strip().upper()

    with get_connection() as conn:
        code_row = conn.execute(
            "SELECT code, linked_phone FROM link_codes WHERE code = ?",
            (normalized_code,),
        ).fetchone()
        if not code_row:
            return {"error": "Link code not found."}
        if not code_row["linked_phone"]:
            return {"error": "That code is not currently linked."}

        conn.execute(
            "DELETE FROM linked_numbers WHERE phone = ?",
            (code_row["linked_phone"],),
        )
        conn.execute(
            "DELETE FROM emergency_contacts WHERE owner_phone = ?",
            (code_row["linked_phone"],),
        )
        conn.execute(
            "DELETE FROM sos_pending WHERE owner_phone = ?",
            (code_row["linked_phone"],),
        )
        conn.execute(
            "UPDATE link_codes SET used_at = NULL, linked_phone = NULL WHERE code = ?",
            (normalized_code,),
        )
        return {"phone": code_row["linked_phone"], "code": normalized_code}


def delete_code(code):
    normalized_code = code.strip().upper()

    with get_connection() as conn:
        code_row = conn.execute(
            "SELECT code, linked_phone FROM link_codes WHERE code = ?",
            (normalized_code,),
        ).fetchone()
        if not code_row:
            return {"error": "Link code not found."}

        if code_row["linked_phone"]:
            conn.execute(
                "DELETE FROM linked_numbers WHERE phone = ?",
                (code_row["linked_phone"],),
            )
            conn.execute(
                "DELETE FROM emergency_contacts WHERE owner_phone = ?",
                (code_row["linked_phone"],),
            )
            conn.execute(
                "DELETE FROM sos_pending WHERE owner_phone = ?",
                (code_row["linked_phone"],),
            )

        conn.execute("DELETE FROM link_codes WHERE code = ?", (normalized_code,))
        return {"code": normalized_code, "phone": code_row["linked_phone"]}


def add_emergency_contact(owner_phone, contact_phone):
    normalized_contact = normalize_phone_number(contact_phone)
    if not normalized_contact:
        return {"error": "Invalid contact number. Use a full phone number, for example CONTACTS +61412345678"}
    if normalized_contact == owner_phone:
        return {"error": "You cannot assign your own number as an emergency contact."}

    with get_connection() as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS total FROM emergency_contacts WHERE owner_phone = ?",
            (owner_phone,),
        ).fetchone()["total"]
        if count >= MAX_CONTACTS:
            return {"error": "You already have 3 emergency contacts. Send CLEARCONTACTS to reset them all."}

        existing = conn.execute(
            """
            SELECT 1
            FROM emergency_contacts
            WHERE owner_phone = ? AND contact_phone = ?
            """,
            (owner_phone, normalized_contact),
        ).fetchone()
        if existing:
            return {"error": "That emergency contact is already assigned."}

        conn.execute(
            "INSERT INTO emergency_contacts (owner_phone, contact_phone) VALUES (?, ?)",
            (owner_phone, normalized_contact),
        )
        remaining = MAX_CONTACTS - (count + 1)
        return {"contact_phone": normalized_contact, "remaining": remaining}


def clear_emergency_contacts(owner_phone):
    with get_connection() as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS total FROM emergency_contacts WHERE owner_phone = ?",
            (owner_phone,),
        ).fetchone()["total"]
        conn.execute("DELETE FROM emergency_contacts WHERE owner_phone = ?", (owner_phone,))
        conn.execute("DELETE FROM sos_pending WHERE owner_phone = ?", (owner_phone,))
        return {"cleared": count}


def get_emergency_contacts(owner_phone):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT contact_phone
            FROM emergency_contacts
            WHERE owner_phone = ?
            ORDER BY created_at ASC, id ASC
            """,
            (owner_phone,),
        ).fetchall()
        return [row["contact_phone"] for row in rows]


def create_sos_pending(owner_phone):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO sos_pending (owner_phone, created_at)
            VALUES (?, CURRENT_TIMESTAMP)
            ON CONFLICT(owner_phone) DO UPDATE SET created_at = CURRENT_TIMESTAMP
            """,
            (owner_phone,),
        )


def has_sos_pending(owner_phone):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM sos_pending WHERE owner_phone = ?",
            (owner_phone,),
        ).fetchone()
        return row is not None


def clear_sos_pending(owner_phone):
    with get_connection() as conn:
        conn.execute("DELETE FROM sos_pending WHERE owner_phone = ?", (owner_phone,))


def list_recent_codes(limit=10):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT code, created_at, used_at, linked_phone
            FROM link_codes
            ORDER BY datetime(created_at) DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def list_linked_numbers_with_contacts():
    with get_connection() as conn:
        linked_rows = conn.execute(
            """
            SELECT phone, linked_at, code
            FROM linked_numbers
            ORDER BY datetime(linked_at) DESC
            """
        ).fetchall()
        results = []

        for row in linked_rows:
            contacts = conn.execute(
                """
                SELECT contact_phone
                FROM emergency_contacts
                WHERE owner_phone = ?
                ORDER BY created_at ASC, id ASC
                """,
                (row["phone"],),
            ).fetchall()
            results.append(
                {
                    "phone": row["phone"],
                    "linked_at": row["linked_at"],
                    "code": row["code"],
                    "contacts": [contact["contact_phone"] for contact in contacts],
                }
            )

        return results
