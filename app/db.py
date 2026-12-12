"""Incident store (SQLite locally, DigitalOcean Managed PostgreSQL in production)."""
from __future__ import annotations

import json
import os
import time
import uuid

from sqlalchemy import JSON, Column, Float, MetaData, String, Table, Text, create_engine, insert, select, update

metadata = MetaData()
incidents = Table(
    "incidents", metadata,
    Column("id", String, primary_key=True),
    Column("created_at", Float),
    Column("source", String),
    Column("title", String),
    Column("severity", String),
    Column("category", String),
    Column("status", String),          # open | awaiting_approval | mitigated | resolved
    Column("summary", Text),
    Column("runbook", String),
    Column("actions", JSON),           # [{"name", "safe", "status"}]
    Column("timeline", JSON),
    Column("raw", JSON),
)


class IncidentStore:
    def __init__(self, url: str | None = None):
        self.engine = create_engine(url or os.getenv("DATABASE_URL", "sqlite:///incidents.db"), future=True)
        metadata.create_all(self.engine)

    def create(self, **fields) -> str:
        iid = "INC-" + uuid.uuid4().hex[:8].upper()
        row = {"id": iid, "created_at": time.time(), "status": "open", "actions": [], "timeline": [], **fields}
        with self.engine.begin() as c:
            c.execute(insert(incidents).values(**row))
        return iid

    def get(self, iid: str) -> dict | None:
        with self.engine.begin() as c:
            r = c.execute(select(incidents).where(incidents.c.id == iid)).mappings().first()
        return dict(r) if r else None

    def update(self, iid: str, **fields) -> None:
        with self.engine.begin() as c:
            c.execute(update(incidents).where(incidents.c.id == iid).values(**fields))

    def add_event(self, iid: str, event: str) -> None:
        inc = self.get(iid)
        tl = list(inc["timeline"] or []) + [{"ts": time.time(), "event": event}]
        self.update(iid, timeline=tl)

    def list(self, status: str | None = None) -> list[dict]:
        q = select(incidents).order_by(incidents.c.created_at.desc())
        if status:
            q = q.where(incidents.c.status == status)
        with self.engine.begin() as c:
            return [dict(r) for r in c.execute(q).mappings()]


def dumps(o) -> str:
    return json.dumps(o, default=str)
