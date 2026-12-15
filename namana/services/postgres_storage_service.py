"""PostgreSQL storage service for Namana data and user geolocation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class PostgresStorage:
    """PostgreSQL-backed storage matching the NamanaStorage interface."""

    def __init__(self, database_url: str) -> None:
        import psycopg2  # type: ignore

        self._psycopg2 = psycopg2
        self.database_url = database_url
        self._init_schema()

    def _connect(self):
        return self._psycopg2.connect(self.database_url)

    def _init_schema(self) -> None:
        ddl = """
        CREATE TABLE IF NOT EXISTS reminders (
            id SERIAL PRIMARY KEY,
            text TEXT NOT NULL,
            when_text TEXT NOT NULL,
            done BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS notes (
            id SERIAL PRIMARY KEY,
            text TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS shopping_list (
            id SERIAL PRIMARY KEY,
            item TEXT NOT NULL,
            quantity TEXT NOT NULL,
            bought BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS saved_objects (
            id SERIAL PRIMARY KEY,
            object_name TEXT UNIQUE NOT NULL,
            location TEXT NOT NULL,
            image_url TEXT,
            updated_at TIMESTAMPTZ NOT NULL
        );
        ALTER TABLE saved_objects ADD COLUMN IF NOT EXISTS image_url TEXT;
        CREATE TABLE IF NOT EXISTS medications (
            id SERIAL PRIMARY KEY,
            medicine TEXT NOT NULL,
            schedule TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS emergency_contacts (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS checkins (
            id SERIAL PRIMARY KEY,
            checkin_date DATE NOT NULL,
            status TEXT NOT NULL,
            timestamp TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS user_locations (
            id SERIAL PRIMARY KEY,
            lat DOUBLE PRECISION NOT NULL,
            lon DOUBLE PRECISION NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS history (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMPTZ NOT NULL,
            user_input TEXT NOT NULL,
            intent TEXT NOT NULL,
            response TEXT NOT NULL,
            confirmed BOOLEAN NOT NULL
        );
        """
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)
            conn.commit()

    def get_state(self) -> dict[str, Any]:
        return {
            "reminders": self.list_reminders(),
            "notes": self.list_notes(),
            "shopping_list": self.list_shopping_items(),
            "objects": self.find_object(""),
            "medications": self.list_medications(),
            "emergency_contacts": [self.get_emergency_contact()] if self.get_emergency_contact() else [],
            "history": self._list_history(),
        }

    def add_reminder(self, text: str, when: str = "unspecified") -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO reminders (text, when_text, done, created_at) VALUES (%s, %s, FALSE, %s) RETURNING id",
                    (text.strip(), when.strip() or "unspecified", now),
                )
                rid = cur.fetchone()[0]
            conn.commit()
        return {"id": rid, "text": text.strip(), "when": when.strip() or "unspecified", "done": False, "created_at": now.isoformat()}

    def list_reminders(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, text, when_text, done, created_at FROM reminders ORDER BY id")
                return [
                    {"id": r[0], "text": r[1], "when": r[2], "done": r[3], "created_at": r[4].isoformat()}
                    for r in cur.fetchall()
                ]

    def add_note(self, text: str) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO notes (text, created_at) VALUES (%s, %s) RETURNING id", (text.strip(), now))
                nid = cur.fetchone()[0]
            conn.commit()
        return {"id": nid, "text": text.strip(), "created_at": now.isoformat()}

    def list_notes(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, text, created_at FROM notes ORDER BY id")
                return [{"id": r[0], "text": r[1], "created_at": r[2].isoformat()} for r in cur.fetchall()]

    def add_shopping_item(self, item_name: str, quantity: str = "1") -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO shopping_list (item, quantity, bought, created_at) VALUES (%s, %s, FALSE, %s) RETURNING id",
                    (item_name.strip(), quantity.strip() or "1", now),
                )
                sid = cur.fetchone()[0]
            conn.commit()
        return {"id": sid, "item": item_name.strip(), "quantity": quantity.strip() or "1", "bought": False, "created_at": now.isoformat()}

    def remove_shopping_item(self, item_name: str) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM shopping_list WHERE id = (SELECT id FROM shopping_list WHERE LOWER(item) LIKE %s LIMIT 1)",
                    (f"%{item_name.strip().lower()}%",),
                )
                deleted = cur.rowcount > 0
            conn.commit()
        return deleted

    def list_shopping_items(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, item, quantity, bought, created_at FROM shopping_list ORDER BY id")
                return [
                    {"id": r[0], "item": r[1], "quantity": r[2], "bought": r[3], "created_at": r[4].isoformat()}
                    for r in cur.fetchall()
                ]

    def save_object_location(
        self,
        object_name: str,
        location: str,
        image_url: str | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO saved_objects (object_name, location, image_url, updated_at)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (object_name) DO UPDATE SET
                        location = EXCLUDED.location,
                        image_url = COALESCE(EXCLUDED.image_url, saved_objects.image_url),
                        updated_at = EXCLUDED.updated_at
                    RETURNING id
                    """,
                    (object_name.strip().lower(), location.strip(), image_url, now),
                )
                oid = cur.fetchone()[0]
            conn.commit()
        return {
            "id": oid,
            "object": object_name.strip(),
            "location": location.strip(),
            "image_url": image_url,
            "updated_at": now.isoformat(),
        }

    def find_object(self, query: str) -> list[dict[str, Any]]:
        target = f"%{query.strip().lower()}%"
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, object_name, location, image_url, updated_at FROM saved_objects WHERE LOWER(object_name) LIKE %s ORDER BY id",
                    (target,),
                )
                return [
                    {"id": r[0], "object": r[1], "location": r[2], "image_url": r[3], "updated_at": r[4].isoformat()}
                    for r in cur.fetchall()
                ]

    def list_objects(self) -> list[dict[str, Any]]:
        return self.find_object("")

    def add_medication(self, medicine: str, schedule: str) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO medications (medicine, schedule, created_at) VALUES (%s, %s, %s) RETURNING id",
                    (medicine.strip(), schedule.strip() or "daily", now),
                )
                mid = cur.fetchone()[0]
            conn.commit()
        return {"id": mid, "medicine": medicine.strip(), "schedule": schedule.strip() or "daily", "created_at": now.isoformat()}

    def list_medications(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, medicine, schedule, created_at FROM medications ORDER BY id")
                return [{"id": r[0], "medicine": r[1], "schedule": r[2], "created_at": r[3].isoformat()} for r in cur.fetchall()]

    def set_emergency_contact(self, name: str, phone: str) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM emergency_contacts")
                cur.execute(
                    "INSERT INTO emergency_contacts (name, phone, updated_at) VALUES (%s, %s, %s) RETURNING id",
                    (name.strip(), phone.strip(), now),
                )
                cid = cur.fetchone()[0]
            conn.commit()
        return {"id": cid, "name": name.strip(), "phone": phone.strip(), "updated_at": now.isoformat()}

    def get_emergency_contact(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name, phone, updated_at FROM emergency_contacts ORDER BY id DESC LIMIT 1")
                row = cur.fetchone()
                if not row:
                    return None
                return {"id": row[0], "name": row[1], "phone": row[2], "updated_at": row[3].isoformat()}

    def add_checkin(self, status: str = "ok") -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        today = now.date()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO checkins (checkin_date, status, timestamp) VALUES (%s, %s, %s)",
                    (today, status, now),
                )
            conn.commit()
        return {"timestamp": now.isoformat(), "date": today.isoformat(), "status": status}

    def has_checked_in_today(self) -> bool:
        today = datetime.now(timezone.utc).date()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM checkins WHERE checkin_date = %s LIMIT 1", (today,))
                return cur.fetchone() is not None

    def save_user_location(self, lat: float, lon: float) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO user_locations (lat, lon, updated_at) VALUES (%s, %s, %s)",
                    (lat, lon, now),
                )
            conn.commit()
        return {"lat": lat, "lon": lon, "updated_at": now.isoformat()}

    def get_last_user_location(self) -> tuple[float, float] | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT lat, lon FROM user_locations ORDER BY id DESC LIMIT 1")
                row = cur.fetchone()
                if not row:
                    return None
                return float(row[0]), float(row[1])

    def log_history(self, user_input: str, intent: str, response: str, confirmed: bool) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO history (timestamp, user_input, intent, response, confirmed) VALUES (%s, %s, %s, %s, %s)",
                    (now, user_input, intent, response, confirmed),
                )
            conn.commit()
        return {"timestamp": now.isoformat(), "user_input": user_input, "intent": intent, "response": response, "confirmed": confirmed}

    def _list_history(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT timestamp, user_input, intent, response, confirmed FROM history ORDER BY id DESC LIMIT 50")
                return [
                    {"timestamp": r[0].isoformat(), "user_input": r[1], "intent": r[2], "response": r[3], "confirmed": r[4]}
                    for r in reversed(cur.fetchall())
                ]
