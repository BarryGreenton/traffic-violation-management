import json
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pymysql
from pymysql.cursors import DictCursor

ROOT = Path(__file__).resolve().parents[2]

if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

DATA_DIR = ROOT / os.getenv("DATA_DIR", "data")


def now():
    return datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None, microsecond=0)


def as_json(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def connection(database=None):
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "traffic"),
        password=os.getenv("DB_PASSWORD", "traffic-local-password"),
        database=database or os.getenv("DB_NAME", "traffic_demo"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        connect_timeout=5,
        read_timeout=20,
        write_timeout=20,
        init_command="SET SESSION time_zone = '+08:00', transaction_isolation = 'READ-COMMITTED'",
    )


class Database:
    def __init__(self, conn):
        self.conn = conn

    def all(self, sql, params=()):
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def one(self, sql, params=()):
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def execute(self, sql, params=()):
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.rowcount

    def insert(self, table, fields):
        # Table and column names in these helpers come from server-side definitions.
        columns = ", ".join(fields)
        slots = ", ".join(["%s"] * len(fields))
        with self.conn.cursor() as cur:
            cur.execute(f"INSERT INTO {table} ({columns}) VALUES ({slots})", tuple(fields.values()))
            return cur.lastrowid

    def update(self, table, fields, key, value):
        if not fields:
            return 0
        assignment = ", ".join(f"{column}=%s" for column in fields)
        return self.execute(f"UPDATE {table} SET {assignment} WHERE {key}=%s", (*fields.values(), value))


@contextmanager
def transaction():
    conn = connection()
    try:
        yield Database(conn)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_session():
    with transaction() as db:
        yield db
