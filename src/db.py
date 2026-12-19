"""Подключение к shopdb. Параметры берутся из .env."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

PG_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "127.0.0.1"),
    "port": int(os.getenv("POSTGRES_PORT", "5434")),
    "dbname": os.getenv("POSTGRES_DB", "shopdb"),
    "user": os.getenv("POSTGRES_USER", "shop"),
    "password": os.getenv("POSTGRES_PASSWORD", "shop_password"),
}


def connect():
    return psycopg2.connect(**PG_CONFIG, connect_timeout=5)


def check_postgres() -> tuple[bool, str]:
    try:
        conn = connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        finally:
            conn.close()
    except Exception as exc:
        return False, f"PostgreSQL недоступен: {exc}"
    target = f"{PG_CONFIG['host']}:{PG_CONFIG['port']} / {PG_CONFIG['dbname']}"
    return True, f"PostgreSQL {target}"
