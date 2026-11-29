"""Small sqlite3-compatible adapter for Cloudflare D1's HTTP query endpoint."""
from __future__ import annotations

import os
import sqlite3
import time

import httpx


class D1Cursor:
    def __init__(self, result: dict):
        self.rows = result.get("results") or []
        meta = result.get("meta") or {}
        self.rowcount = int(meta.get("changes") or 0)
        self.lastrowid = meta.get("last_row_id")

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows

    def __iter__(self):
        return iter(self.rows)


class D1Connection:
    def __init__(self):
        self.url = os.environ["CF_GATEWAY_URL"].rstrip("/") + "/query"
        token = os.environ["CF_GATEWAY_SECRET"]
        self.client = httpx.Client(timeout=45, headers={"Authorization": f"Bearer {token}"})
        self.row_factory = sqlite3.Row

    def execute(self, sql: str, params=()) -> D1Cursor:
        if sql.strip().upper() == "PRAGMA JOURNAL_MODE=WAL":
            return D1Cursor({})
        payload = {"sql": sql, "params": list(params)}
        for attempt in range(3):
            response = self.client.post(self.url, json=payload)
            if response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            response.raise_for_status()
            data = response.json()
            if not data.get("success") or not data.get("result") or not data["result"][0].get("success", False):
                raise RuntimeError(f"D1 query failed: {data.get('errors') or data.get('result')}")
            return D1Cursor(data["result"][0])
        raise RuntimeError("D1 request retries exhausted")

    def executescript(self, script: str) -> None:
        for statement in script.split(";"):
            if statement.strip():
                self.execute(statement)

    def close(self) -> None:
        self.client.close()
