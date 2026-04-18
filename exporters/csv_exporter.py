from __future__ import annotations

import csv
from pathlib import Path

from storage.database import Database


def _dump_query(db: Database, sql: str, headers: list[str], out_path: Path) -> None:
    with db.connect() as conn, out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        rows = conn.execute(sql).fetchall()
        for row in rows:
            w.writerow([row[h] for h in headers])


def export_all_csv(db: Database, output_dir: str = "exports_output") -> str:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    _dump_query(
        db,
        "SELECT run_id, normalized_url, status_code, depth, content_type, canonical_url, noindex FROM pages ORDER BY id DESC",
        ["run_id", "normalized_url", "status_code", "depth", "content_type", "canonical_url", "noindex"],
        out / "pages.csv",
    )
    _dump_query(
        db,
        "SELECT run_id, source_url, target_url, normalized_target, nofollow FROM links ORDER BY id DESC",
        ["run_id", "source_url", "target_url", "normalized_target", "nofollow"],
        out / "links.csv",
    )
    _dump_query(
        db,
        "SELECT run_id, issue_type, severity, url, source_url, details, created_at FROM issues ORDER BY id DESC",
        ["run_id", "issue_type", "severity", "url", "source_url", "details", "created_at"],
        out / "issues.csv",
    )
    return str(out.resolve())
