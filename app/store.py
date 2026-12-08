"""Small durable JSON registry; SQLite locally, PostgreSQL in Compose."""
from datetime import datetime, timezone
import uuid
from sqlalchemy import create_engine, MetaData, Table, Column, String, JSON, select, update, insert
from .config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}, pool_pre_ping=True)
meta = MetaData()
records = Table("records", meta, Column("id", String(80), primary_key=True), Column("kind", String(30), index=True), Column("payload", JSON), Column("updated_at", String(40)))
meta.create_all(engine)


def now():
    return datetime.now(timezone.utc).isoformat()


def uid(prefix):
    return prefix + "_" + uuid.uuid4().hex[:12]


def put(kind, data):
    data = {**data, "updated_at": now()}
    with engine.begin() as con:
        found = con.execute(select(records.c.id).where(records.c.id == data["id"])).first()
        values = dict(kind=kind, payload=data, updated_at=data["updated_at"])
        if found:
            con.execute(update(records).where(records.c.id == data["id"]).values(**values))
        else:
            con.execute(insert(records).values(id=data["id"], **values))
    return data


def get(key):
    with engine.connect() as con:
        row = con.execute(select(records.c.payload).where(records.c.id == key)).first()
    return row[0] if row else None


def listing(kind):
    with engine.connect() as con:
        return [x[0] for x in con.execute(select(records.c.payload).where(records.c.kind == kind).order_by(records.c.updated_at.desc()))]


def patch(key, **changes):
    with engine.begin() as con:
        row = con.execute(select(records.c.kind, records.c.payload).where(records.c.id == key)).first()
        if not row:
            raise KeyError(key)
        data = {**row[1], **changes, "updated_at": now()}
        con.execute(update(records).where(records.c.id == key).values(payload=data, updated_at=data["updated_at"]))
    return data
