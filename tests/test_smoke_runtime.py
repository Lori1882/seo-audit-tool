import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

try:
    from PySide6.QtWidgets import QApplication
    PYSIDE_AVAILABLE = True
except ModuleNotFoundError:  # pragma: no cover - environment dependent
    QApplication = None
    PYSIDE_AVAILABLE = False

from core.crawler import FastCrawler
from exporters.csv_exporter import export_all_csv
from storage.database import Database
from storage.repositories import AssetsRepo, CmsSignalsRepo, EventsRepo, IssuesRepo, LinksRepo, PagesRepo, RunRecord, RunsRepo


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ["/", ""]:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b'<a href="/about">About</a>')
            return
        if self.path == "/about":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b'<a href="/">Home</a>')
            return
        if self.path == "/sitemap.xml":
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.end_headers()
            xml = f"""<?xml version='1.0' encoding='UTF-8'?>
<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>
  <url><loc>http://127.0.0.1:{self.server.server_address[1]}/</loc></url>
  <url><loc>http://127.0.0.1:{self.server.server_address[1]}/about</loc></url>
</urlset>"""
            self.wfile.write(xml.encode())
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        return


@unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 is required for runtime smoke tests")
class RuntimeSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.main import main
        from ui.main_window import MainWindow

        cls.main = main
        cls.MainWindow = MainWindow
        cls.app = QApplication.instance() or QApplication([])

    def test_import_entrypoint(self):
        self.assertTrue(callable(self.main))

    def test_qt_window_can_be_created(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "smoke.sqlite3")
            db.initialize()
            window = self.MainWindow(db)
            self.assertIsNotNone(window)
            window.close()

    def test_minimal_crawl_and_csv_export(self):
        server = HTTPServer(("127.0.0.1", 0), _Handler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        time.sleep(0.05)

        try:
            with tempfile.TemporaryDirectory() as td:
                db = Database(Path(td) / "crawl.sqlite3")
                db.initialize()
                run_id = RunsRepo(db).create(RunRecord(root_url=f"http://127.0.0.1:{port}", mode="fast"))
                crawler = FastCrawler(
                    run_id=run_id,
                    pages_repo=PagesRepo(db),
                    links_repo=LinksRepo(db),
                    issues_repo=IssuesRepo(db),
                    events_repo=EventsRepo(db),
                    cms_repo=CmsSignalsRepo(db),
                    assets_repo=AssetsRepo(db),
                    max_pages=20,
                )
                result = crawler.crawl(f"http://127.0.0.1:{port}", is_paused=lambda: False, is_stopped=lambda: False)
                self.assertGreaterEqual(result.pages, 2)

                out_dir = export_all_csv(db, output_dir=str(Path(td) / "exports"))
                self.assertTrue((Path(out_dir) / "pages.csv").exists())
                self.assertTrue((Path(out_dir) / "links.csv").exists())
                self.assertTrue((Path(out_dir) / "issues.csv").exists())
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
