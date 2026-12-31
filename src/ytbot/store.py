from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from ytbot.paths import DB_PATH, ensure_dirs

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    mode TEXT NOT NULL,
    language TEXT NOT NULL,
    voice TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '[]',
    scenes_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER,
    title TEXT NOT NULL,
    mode TEXT NOT NULL,
    language TEXT NOT NULL,
    voice TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '[]',
    scenes_json TEXT NOT NULL,
    video_path TEXT NOT NULL,
    thumb_path TEXT,
    duration_s REAL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(job_id) REFERENCES jobs(id)
);

CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    client_secret_file TEXT NOT NULL,
    token_file TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS uploads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    youtube_id TEXT,
    status TEXT NOT NULL,
    error TEXT,
    uploaded_at TEXT NOT NULL,
    FOREIGN KEY(video_id) REFERENCES videos(id),
    FOREIGN KEY(channel_id) REFERENCES channels(id)
);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    ensure_dirs()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


def enqueue_job(
    *,
    title: str,
    mode: str,
    language: str,
    voice: str,
    description: str,
    tags: list[str],
    scenes_json: str,
) -> int:
    init_db()
    now = utcnow()
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO jobs(title, mode, language, voice, description, tags, scenes_json, status, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                title,
                mode,
                language,
                voice,
                description,
                json.dumps(tags, ensure_ascii=False),
                scenes_json,
                "queued",
                now,
                now,
            ),
        )
        return int(cur.lastrowid)


def list_jobs(limit: int = 100) -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def next_queued_job() -> dict[str, Any] | None:
    init_db()
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM jobs WHERE status='queued' ORDER BY id ASC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


def update_job(job_id: int, **fields: Any) -> None:
    fields["updated_at"] = utcnow()
    keys = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [job_id]
    with connect() as conn:
        conn.execute(f"UPDATE jobs SET {keys} WHERE id=?", vals)


def clear_queued_jobs() -> int:
    init_db()
    with connect() as conn:
        cur = conn.execute("DELETE FROM jobs WHERE status='queued'")
        return int(cur.rowcount)


def add_video(
    *,
    job_id: int | None,
    title: str,
    mode: str,
    language: str,
    voice: str,
    description: str,
    tags: str,
    scenes_json: str,
    video_path: str,
    thumb_path: str,
    duration_s: float,
) -> int:
    init_db()
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO videos(job_id, title, mode, language, voice, description, tags, scenes_json,
               video_path, thumb_path, duration_s, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                job_id,
                title,
                mode,
                language,
                voice,
                description,
                tags,
                scenes_json,
                video_path,
                thumb_path,
                duration_s,
                utcnow(),
            ),
        )
        return int(cur.lastrowid)


def list_videos(limit: int = 100) -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM videos ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_video(video_id: int) -> dict[str, Any] | None:
    init_db()
    with connect() as conn:
        row = conn.execute("SELECT * FROM videos WHERE id=?", (video_id,)).fetchone()
        return dict(row) if row else None


def add_channel(name: str, client_secret_file: str, token_file: str) -> int:
    init_db()
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO channels(name, client_secret_file, token_file, created_at) VALUES (?,?,?,?)",
            (name, client_secret_file, token_file, utcnow()),
        )
        return int(cur.lastrowid)


def list_channels() -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        rows = conn.execute("SELECT * FROM channels ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]


def get_channel(channel_id: int) -> dict[str, Any] | None:
    init_db()
    with connect() as conn:
        row = conn.execute("SELECT * FROM channels WHERE id=?", (channel_id,)).fetchone()
        return dict(row) if row else None


def delete_channel(channel_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM channels WHERE id=?", (channel_id,))


def add_upload(
    video_id: int,
    channel_id: int,
    youtube_id: str | None,
    status: str,
    error: str | None = None,
) -> int:
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO uploads(video_id, channel_id, youtube_id, status, error, uploaded_at)
               VALUES (?,?,?,?,?,?)""",
            (video_id, channel_id, youtube_id, status, error, utcnow()),
        )
        return int(cur.lastrowid)


def uploads_for_video(video_id: int) -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        rows = conn.execute(
            """SELECT u.*, c.name AS channel_name
               FROM uploads u JOIN channels c ON c.id = u.channel_id
               WHERE u.video_id=? ORDER BY u.id DESC""",
            (video_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def library_rows(limit: int = 100) -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        videos = conn.execute(
            "SELECT * FROM videos ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        out = []
        for v in videos:
            item = dict(v)
            ups = conn.execute(
                """SELECT u.*, c.name AS channel_name
                   FROM uploads u JOIN channels c ON c.id = u.channel_id
                   WHERE u.video_id=? ORDER BY u.id ASC""",
                (v["id"],),
            ).fetchall()
            item["uploads"] = [dict(u) for u in ups]
            out.append(item)
        return out


def stats() -> dict[str, int]:
    init_db()
    with connect() as conn:

        def count(sql: str) -> int:
            return int(conn.execute(sql).fetchone()[0])

        return {
            "queued": count("SELECT COUNT(*) FROM jobs WHERE status='queued'"),
            "running": count("SELECT COUNT(*) FROM jobs WHERE status='running'"),
            "failed": count("SELECT COUNT(*) FROM jobs WHERE status='failed'"),
            "videos": count("SELECT COUNT(*) FROM videos"),
            "channels": count("SELECT COUNT(*) FROM channels"),
            "uploads": count("SELECT COUNT(*) FROM uploads WHERE status='uploaded'"),
        }
