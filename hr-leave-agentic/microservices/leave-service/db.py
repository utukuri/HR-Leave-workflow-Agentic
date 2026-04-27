"""
Leave Microservice — Database Layer
====================================
Mocks: PostgreSQL (RDS Aurora) on EKS
Actual: SQLite with same schema

Tables:
  employees   — employee master
  leave_types — leave type config
  leave_balances — per-employee per-type balance
  leave_applications — leave request records
  leave_events — audit / Kafka-equivalent events
"""

import sqlite3
import os
from pathlib import Path
from datetime import datetime

DB_PATH = os.getenv("SQLITE_DB_PATH", "./leave.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    """Create schema and seed data."""
    conn = get_conn()
    cur  = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS employees (
        employee_id   TEXT PRIMARY KEY,
        name          TEXT NOT NULL,
        email         TEXT NOT NULL,
        department    TEXT,
        manager_id    TEXT,
        status        TEXT DEFAULT 'ACTIVE',
        joined_date   TEXT,
        password_hash TEXT
    );

    CREATE TABLE IF NOT EXISTS leave_types (
        type_code   TEXT PRIMARY KEY,
        type_name   TEXT NOT NULL,
        annual_quota INTEGER,
        carry_forward INTEGER DEFAULT 0,
        max_consecutive INTEGER
    );

    CREATE TABLE IF NOT EXISTS leave_balances (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id TEXT NOT NULL,
        leave_type  TEXT NOT NULL,
        year        INTEGER NOT NULL,
        total_days  REAL DEFAULT 0,
        used_days   REAL DEFAULT 0,
        pending_days REAL DEFAULT 0,
        UNIQUE(employee_id, leave_type, year)
    );

    CREATE TABLE IF NOT EXISTS leave_applications (
        application_id TEXT PRIMARY KEY,
        employee_id    TEXT NOT NULL,
        leave_type     TEXT NOT NULL,
        start_date     TEXT NOT NULL,
        end_date       TEXT NOT NULL,
        num_days       REAL NOT NULL,
        reason         TEXT,
        status         TEXT DEFAULT 'PENDING',
        applied_at     TEXT,
        approved_at    TEXT,
        approved_by    TEXT,
        cancelled_at   TEXT
    );

    CREATE TABLE IF NOT EXISTS leave_events (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        topic       TEXT NOT NULL,
        payload     TEXT NOT NULL,
        published_at TEXT NOT NULL
    );
    """)

    # ── Seed employees ─────────────────────────────────────────────────────
    cur.executemany("""
        INSERT OR IGNORE INTO employees
            (employee_id, name, email, department, manager_id, status, joined_date, password_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        ("E001", "Alice Johnson",  "alice.johnson@globalcorp.com",  "Engineering", "M001", "ACTIVE", "2022-03-15", "password123"),
        ("E002", "Bob Smith",      "bob.smith@globalcorp.com",      "Marketing",   "M002", "ACTIVE", "2021-07-01", "password123"),
        ("E003", "Carol Williams", "carol.w@globalcorp.com",        "Finance",     "M001", "ACTIVE", "2023-01-10", "password123"),
        ("M001", "David Manager",  "david.m@globalcorp.com",        "Engineering", None,   "ACTIVE", "2019-06-01", "password123"),
        ("M002", "Eve Director",   "eve.d@globalcorp.com",          "Marketing",   None,   "ACTIVE", "2018-01-01", "password123"),
    ])

    # ── Seed leave types ───────────────────────────────────────────────────
    cur.executemany("""
        INSERT OR IGNORE INTO leave_types
            (type_code, type_name, annual_quota, carry_forward, max_consecutive)
        VALUES (?, ?, ?, ?, ?)
    """, [
        ("CL", "Casual Leave",  12, 0,  3),
        ("SL", "Sick Leave",    12, 30, 30),
        ("EL", "Earned Leave",  18, 45, 30),
    ])

    # ── Seed balances for 2025 ─────────────────────────────────────────────
    year = 2025
    balances = []
    for emp in ["E001", "E002", "E003", "M001", "M002"]:
        balances += [
            (emp, "CL", year, 12, 4, 0),
            (emp, "SL", year, 12, 2, 0),
            (emp, "EL", year, 18, 5, 0),
        ]
    cur.executemany("""
        INSERT OR IGNORE INTO leave_balances
            (employee_id, leave_type, year, total_days, used_days, pending_days)
        VALUES (?, ?, ?, ?, ?, ?)
    """, balances)

    conn.commit()
    conn.close()
    print(f"✅  DB initialised at {os.path.abspath(DB_PATH)}")


if __name__ == "__main__":
    init_db()
