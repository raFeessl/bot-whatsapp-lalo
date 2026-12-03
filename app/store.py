"""Almacenamiento SQLite: historial, mensajes procesados, folios, bajas y gasto."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS processed (msg_id TEXT PRIMARY KEY, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT NOT NULL, role TEXT NOT NULL,
  content TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS messages_phone ON messages(phone, id);
CREATE TABLE IF NOT EXISTS requests (
  n INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT NOT NULL, data TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pendiente', amount INTEGER, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS optouts (phone TEXT PRIMARY KEY, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS spend (month TEXT PRIMARY KEY, usd REAL NOT NULL);
CREATE TABLE IF NOT EXISTS cap_alerts (month TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS evals (phone TEXT NOT NULL, tipo TEXT NOT NULL, PRIMARY KEY (phone, tipo));
CREATE TABLE IF NOT EXISTS referrals (phone TEXT PRIMARY KEY, code TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS noticed (phone TEXT PRIMARY KEY, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT NOT NULL, body TEXT NOT NULL, at TEXT NOT NULL);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path: str):
        self.path = path
        with self._conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            yield conn
            conn.commit()
        finally:
            conn.close()

    # Deduplicación de webhooks
    def mark_processed(self, msg_id: str) -> bool:
        with self._conn() as c:
            cur = c.execute("INSERT OR IGNORE INTO processed VALUES (?, ?)", (msg_id, _now()))
            return cur.rowcount == 1

    # Historial (solo se agrega)
    def append_message(self, phone: str, role: str, content_json: str) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO messages (phone, role, content, at) VALUES (?, ?, ?, ?)",
                      (phone, role, content_json, _now()))

    def history(self, phone: str, limit: int = 40) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT role, content FROM (SELECT id, role, content FROM messages WHERE phone=? "
                "ORDER BY id DESC LIMIT ?) ORDER BY id", (phone, limit)).fetchall()
        return [{"role": r["role"], "content": json.loads(r["content"])} for r in rows]

    def last_inbound_at(self, phone: str) -> datetime | None:
        with self._conn() as c:
            row = c.execute("SELECT at FROM messages WHERE phone=? AND role='user' "
                            "ORDER BY id DESC LIMIT 1", (phone,)).fetchone()
        return datetime.fromisoformat(row["at"]) if row else None

    def delete_history(self, phone: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM messages WHERE phone=?", (phone,))
            c.execute("DELETE FROM referrals WHERE phone=?", (phone,))

    # Recomendaciones (comisión a planners): se queda el primer código
    def set_referral(self, phone: str, code: str) -> None:
        with self._conn() as c:
            c.execute("INSERT OR IGNORE INTO referrals (phone, code, at) VALUES (?, ?, ?)", (phone, code, _now()))

    def get_referral(self, phone: str) -> str | None:
        with self._conn() as c:
            row = c.execute("SELECT code FROM referrals WHERE phone=?", (phone,)).fetchone()
        return row[0] if row else None

    # Solicitudes y folios
    def create_request(self, phone: str, data: dict) -> str:
        with self._conn() as c:
            cur = c.execute("INSERT INTO requests (phone, data, at) VALUES (?, ?, ?)",
                            (phone, json.dumps(data, ensure_ascii=False), _now()))
            return f"L-{cur.lastrowid:04d}"

    @staticmethod
    def _folio_n(folio: str) -> int | None:
        try:
            prefix, n = folio.strip().upper().split("-", 1)
            return int(n) if prefix == "L" else None
        except ValueError:
            return None

    def get_request(self, folio: str) -> dict | None:
        n = self._folio_n(folio)
        if n is None:
            return None
        with self._conn() as c:
            row = c.execute("SELECT * FROM requests WHERE n=?", (n,)).fetchone()
        if not row:
            return None
        return {"folio": f"L-{row['n']:04d}", "phone": row["phone"], "data": json.loads(row["data"]),
                "status": row["status"], "amount": row["amount"]}

    def set_request_status(self, folio: str, status: str, amount: int | None = None) -> None:
        n = self._folio_n(folio)
        with self._conn() as c:
            c.execute("UPDATE requests SET status=?, amount=COALESCE(?, amount) WHERE n=?",
                      (status, amount, n))

    # Bajas
    def opt_out(self, phone: str) -> None:
        with self._conn() as c:
            c.execute("INSERT OR IGNORE INTO optouts VALUES (?, ?)", (phone, _now()))

    def opt_in(self, phone: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM optouts WHERE phone=?", (phone,))

    def mark_evaluated(self, phone: str, tipo: str) -> bool:
        """True solo la primera vez por cliente y tipo de evento (evita adivinar el mínimo)."""
        with self._conn() as c:
            return c.execute("INSERT OR IGNORE INTO evals VALUES (?, ?)", (phone, tipo)).rowcount == 1

    def is_opted_out(self, phone: str) -> bool:
        with self._conn() as c:
            return c.execute("SELECT 1 FROM optouts WHERE phone=?", (phone,)).fetchone() is not None

    def mark_noticed(self, phone: str) -> bool:
        """True solo la primera vez: sirve para mandar el aviso de privacidad una vez."""
        with self._conn() as c:
            return c.execute("INSERT OR IGNORE INTO noticed VALUES (?, ?)", (phone, _now())).rowcount == 1

    # Gasto mensual
    def add_spend(self, month: str, usd: float) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO spend VALUES (?, ?) ON CONFLICT(month) DO UPDATE SET usd = usd + ?",
                      (month, usd, usd))

    def spend(self, month: str) -> float:
        with self._conn() as c:
            row = c.execute("SELECT usd FROM spend WHERE month=?", (month,)).fetchone()
        return float(row["usd"]) if row else 0.0

    def flag_cap_alert(self, month: str) -> bool:
        with self._conn() as c:
            return c.execute("INSERT OR IGNORE INTO cap_alerts VALUES (?)", (month,)).rowcount == 1

    # Bandeja de salida en modo simulación
    def add_outbox(self, phone: str, body: str) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO outbox (phone, body, at) VALUES (?, ?, ?)", (phone, body, _now()))

    def outbox(self, phone: str | None = None) -> list[dict]:
        with self._conn() as c:
            q = "SELECT phone, body FROM outbox" + (" WHERE phone=?" if phone else "") + " ORDER BY id"
            rows = c.execute(q, (phone,) if phone else ()).fetchall()
        return [dict(r) for r in rows]
