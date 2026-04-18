import tempfile
import unittest
from pathlib import Path

from storage.database import Database
from storage.repositories import EventsRepo, IssuesRepo, PagesRepo, RunRecord, RunsRepo


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tmpdir.name) / "test.sqlite3")
        self.db.initialize()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_tables_created(self):
        expected = {"runs", "pages", "links", "assets", "issues", "events", "cms_signals"}
        with self.db.connect() as conn:
            rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        self.assertTrue(expected.issubset({r['name'] for r in rows}))

    def test_incremental_write(self):
        run_id = RunsRepo(self.db).create(RunRecord(root_url="https://example.com", mode="fast"))
        PagesRepo(self.db).upsert(
            {
                "run_id": run_id,
                "url": "https://example.com",
                "normalized_url": "https://example.com/",
                "host": "example.com",
                "status_code": 200,
                "title": "home",
                "content_type": "text/html",
                "canonical_url": "https://example.com/",
                "noindex": 0,
                "depth": 0,
                "fetched_at": None,
            }
        )
        IssuesRepo(self.db).add(
            {
                "run_id": run_id,
                "issue_type": "missing_canonical",
                "severity": "medium",
                "url": "https://example.com",
                "source_url": None,
                "details": "none",
            }
        )
        EventsRepo(self.db).add(
            {
                "run_id": run_id,
                "event_type": "crawl_page",
                "message": "ok",
                "payload": "200",
            }
        )
        with self.db.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) n FROM pages").fetchone()["n"], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) n FROM issues").fetchone()["n"], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) n FROM events").fetchone()["n"], 1)


if __name__ == "__main__":
    unittest.main()
