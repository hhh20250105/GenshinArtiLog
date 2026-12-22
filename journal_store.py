"""Persistence shared by the Windows app and the optional web UI."""
from contextlib import closing
import json
import sqlite3
from uuid import uuid4


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS drops (id TEXT UNIQUE NOT NULL, entry TEXT NOT NULL)")


def records(path):
    with closing(sqlite3.connect(path)) as db:
        return [dict(id=uid, **json.loads(raw)) for uid,raw in db.execute(
            "SELECT id,entry FROM drops ORDER BY rowid DESC")]


def add_records(path, entries):
    entries = [dict(entry, id=uuid4().hex) for entry in entries]
    with closing(sqlite3.connect(path)) as db, db:
        db.executemany("INSERT INTO drops VALUES (?,?)", [
            (item["id"], json.dumps({k:v for k,v in item.items() if k!="id"}))
            for item in entries])
    return entries


def change_record(path, uid, entry):
    with closing(sqlite3.connect(path)) as db, db:
        if entry is None:
            return db.execute("DELETE FROM drops WHERE id=?", (uid,)).rowcount
        content = json.dumps({k:v for k,v in entry.items() if k!="id"})
        return db.execute("UPDATE drops SET entry=? WHERE id=?", (content, uid)).rowcount
