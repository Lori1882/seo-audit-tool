from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from storage.database import Database


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class RunRecord:
    root_url: str
    mode: str
    status: str = "running"


class BaseRepo:
    def __init__(self, db: Database) -> None:
        self.db = db


class RunsRepo(BaseRepo):
    def create(self, row: RunRecord) -> int:
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO runs (root_url, mode, status, started_at) VALUES (?, ?, ?, ?)",
                (row.root_url, row.mode, row.status, now_iso()),
            )
            return int(cur.lastrowid)

    def finish(self, run_id: int, status: str = "finished") -> None:
        with self.db.connect() as conn:
            conn.execute("UPDATE runs SET status=?, ended_at=? WHERE id=?", (status, now_iso(), run_id))


class PagesRepo(BaseRepo):
    def upsert(self, row: dict[str, Any]) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO pages (
                    run_id, url, normalized_url, host, status_code, title, content_type, canonical_url, noindex, depth, fetched_at
                ) VALUES (
                    :run_id, :url, :normalized_url, :host, :status_code, :title, :content_type, :canonical_url, :noindex, :depth, :fetched_at
                )
                ON CONFLICT(run_id, normalized_url) DO UPDATE SET
                    status_code=excluded.status_code,
                    title=excluded.title,
                    content_type=excluded.content_type,
                    canonical_url=excluded.canonical_url,
                    noindex=excluded.noindex,
                    depth=MIN(pages.depth, excluded.depth),
                    fetched_at=excluded.fetched_at
                """,
                row,
            )

    def fetch_recent(self, limit: int = 2000) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT normalized_url, status_code, depth FROM pages ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]


class LinksRepo(BaseRepo):
    def add_many(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with self.db.connect() as conn:
            conn.executemany(
                """INSERT INTO links (run_id, source_url, target_url, normalized_target, anchor_text, nofollow)
                VALUES (:run_id, :source_url, :target_url, :normalized_target, :anchor_text, :nofollow)""",
                rows,
            )


class AssetsRepo(BaseRepo):
    def add_many(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with self.db.connect() as conn:
            conn.executemany(
                """INSERT INTO assets (run_id, page_url, asset_url, normalized_asset, asset_type, status_code)
                VALUES (:run_id, :page_url, :asset_url, :normalized_asset, :asset_type, :status_code)""",
                rows,
            )


class IssuesRepo(BaseRepo):
    def add(self, row: dict[str, Any]) -> None:
        payload = {**row, "created_at": now_iso()}
        with self.db.connect() as conn:
            conn.execute(
                """INSERT INTO issues (run_id, issue_type, severity, url, source_url, details, created_at)
                VALUES (:run_id, :issue_type, :severity, :url, :source_url, :details, :created_at)""",
                payload,
            )

    def fetch_summary(self, run_id: int) -> dict[str, int]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT severity, COUNT(*) AS n FROM issues WHERE run_id=? GROUP BY severity", (run_id,)
            ).fetchall()
        out = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for row in rows:
            out[row["severity"]] = row["n"]
        return out


class EventsRepo(BaseRepo):
    def add(self, row: dict[str, Any]) -> None:
        payload = {**row, "created_at": now_iso()}
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO events (run_id, event_type, message, payload, created_at) VALUES (:run_id, :event_type, :message, :payload, :created_at)",
                payload,
            )


class CmsSignalsRepo(BaseRepo):
    def add_many(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with self.db.connect() as conn:
            conn.executemany(
                """INSERT INTO cms_signals (run_id, url, detector, signal_key, signal_value, confidence)
                VALUES (:run_id, :url, :detector, :signal_key, :signal_value, :confidence)""",
                rows,
            )

    def aggregate(self, run_id: int) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT detector, MAX(confidence) AS confidence FROM cms_signals WHERE run_id=? GROUP BY detector ORDER BY confidence DESC",
                (run_id,),
            ).fetchall()
        return [dict(r) for r in rows]
