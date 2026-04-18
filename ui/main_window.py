from __future__ import annotations

from collections import deque

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTableView,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.worker import CrawlConfig, CrawlController
from exporters.csv_exporter import export_all_csv
from storage.database import Database
from storage.repositories import CmsSignalsRepo
from ui.models import SimpleTableModel
from ui.theme import DARK_THEME


class MainWindow(QMainWindow):
    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.setWindowTitle("SEO Audit Desktop (Windows-first)")
        self.resize(1500, 920)
        self.setStyleSheet(DARK_THEME)

        self.controller = CrawlController(db)
        self.controller.page_batch_ready.connect(self._on_page_batch)
        self.controller.event_batch_ready.connect(self._on_event_batch)
        self.controller.crawl_finished.connect(self._on_finished)
        self.controller.crawl_error.connect(self._on_error)

        self.event_cache = deque(maxlen=200)
        self.active_run_id: int | None = None

        self.pages_model = SimpleTableModel(["URL", "Status", "Depth", "Discovered"]) 
        self.issues_model = SimpleTableModel(["Severity", "Issue", "URL", "Details"])
        self.sections_model = SimpleTableModel(["Section", "Count"])
        self.templates_model = SimpleTableModel(["Template", "Count"])
        self.clusters_model = SimpleTableModel(["Cluster", "Count"])

        self.start_url_input = QLineEdit("example.com")
        self.start_btn = QPushButton("Start")
        self.pause_btn = QPushButton("Pause")
        self.stop_btn = QPushButton("Stop")
        self.export_btn = QPushButton("Export CSV")

        self._build_ui()
        self._wire_events()
        self.setStatusBar(QStatusBar())

    def _build_ui(self) -> None:
        nav = QListWidget()
        nav.addItems(["Dashboard", "Crawl", "Issues", "URLs", "Structure", "Site Context", "Exports", "Settings"])
        nav.setCurrentRow(0)
        nav.currentRowChanged.connect(self._switch_module)

        self.module_stack = QStackedWidget()
        self.module_stack.addWidget(self._build_dashboard_view())
        self.module_stack.addWidget(self._build_crawl_view())
        self.module_stack.addWidget(self._build_issues_view())
        self.module_stack.addWidget(self._build_structure_view())
        self.module_stack.addWidget(self._placeholder("URLs coming in next step"))
        self.module_stack.addWidget(self._build_site_context_view())
        self.module_stack.addWidget(self._placeholder("Exports: use right panel button"))
        self.module_stack.addWidget(self._placeholder("Settings placeholder"))

        right = self._build_right_controls()
        middle = QSplitter(Qt.Horizontal)
        middle.addWidget(nav)
        middle.addWidget(self.module_stack)
        middle.addWidget(right)
        middle.setSizes([220, 930, 320])

        self.inspector = QTextEdit("Inspector: click table rows to view details")
        self.inspector.setReadOnly(True)

        root = QSplitter(Qt.Vertical)
        root.addWidget(middle)
        root.addWidget(self.inspector)
        root.setSizes([700, 220])

        self.setCentralWidget(root)

    def _build_dashboard_view(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)

        self.health_label = QLabel("Health Score: 100")
        self.cms_label = QLabel("CMS: unknown")
        self.pages_label = QLabel("Pages Crawled: 0")
        self.discovered_label = QLabel("Discovered Links: 0")
        self.elapsed_label = QLabel("Elapsed: 0s")
        self.severity_label = QLabel("Critical/High/Medium/Low: 0 / 0 / 0 / 0")
        self.status_label = QLabel("Status: idle")

        for widget in [
            self.health_label,
            self.cms_label,
            self.pages_label,
            self.discovered_label,
            self.elapsed_label,
            self.severity_label,
            self.status_label,
        ]:
            layout.addWidget(widget)

        self.live_feed_dashboard = QTextEdit()
        self.live_feed_dashboard.setReadOnly(True)
        layout.addWidget(QLabel("Live Feed"))
        layout.addWidget(self.live_feed_dashboard)
        return box

    def _build_crawl_view(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        self.current_url_label = QLabel("Current URL: -")
        self.progress_label = QLabel("Progress: 0")
        layout.addWidget(self.current_url_label)
        layout.addWidget(self.progress_label)

        self.live_feed_crawl = QTextEdit()
        self.live_feed_crawl.setReadOnly(True)
        layout.addWidget(QLabel("Live Feed"))
        layout.addWidget(self.live_feed_crawl)

        self.logs_view = QTextEdit()
        self.logs_view.setReadOnly(True)
        layout.addWidget(QLabel("Logs"))
        layout.addWidget(self.logs_view)

        self.pages_table = QTableView()
        self.pages_table.setModel(self.pages_model)
        self.pages_table.setWordWrap(False)
        self.pages_table.clicked.connect(lambda idx: self._inspect_from_model(self.pages_model, idx.row()))
        layout.addWidget(QLabel("Pages"))
        layout.addWidget(self.pages_table)
        return box

    def _build_issues_view(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        table = QTableView()
        table.setModel(self.issues_model)
        table.setWordWrap(False)
        table.clicked.connect(lambda idx: self._inspect_from_model(self.issues_model, idx.row()))
        layout.addWidget(table)
        return box

    def _build_structure_view(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)

        for title, model in [
            ("Sections", self.sections_model),
            ("Templates", self.templates_model),
            ("Clusters", self.clusters_model),
        ]:
            layout.addWidget(QLabel(title))
            table = QTableView()
            table.setModel(model)
            table.setWordWrap(False)
            table.horizontalHeader().setStretchLastSection(True)
            layout.addWidget(table)

        return box

    def _build_site_context_view(self) -> QWidget:
        box = QWidget()
        form = QFormLayout(box)
        self.site_context_cms = QLabel("unknown")
        self.site_context_conf = QLabel("0")
        self.site_context_signals = QLabel("-")
        self.site_context_host = QLabel("-")
        self.site_context_canonical = QLabel("-")
        self.site_context_robots = QLabel("unknown")
        self.site_context_mode = QLabel("fast")
        form.addRow("Detected CMS", self.site_context_cms)
        form.addRow("Confidence", self.site_context_conf)
        form.addRow("CMS Signals", self.site_context_signals)
        form.addRow("Primary Host", self.site_context_host)
        form.addRow("Canonical Host", self.site_context_canonical)
        form.addRow("Robots Status", self.site_context_robots)
        form.addRow("Crawl Mode", self.site_context_mode)
        return box

    def _build_right_controls(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.addWidget(QLabel("Crawl Controls"))

        controls = QHBoxLayout()
        controls.addWidget(self.start_btn)
        controls.addWidget(self.pause_btn)
        controls.addWidget(self.stop_btn)
        layout.addLayout(controls)

        layout.addWidget(QLabel("Start URL"))
        layout.addWidget(self.start_url_input)
        layout.addWidget(self.export_btn)

        layout.addWidget(QLabel("Filters"))
        self.filter_severity = QLineEdit()
        self.filter_severity.setPlaceholderText("severity: critical/high/medium/low")
        layout.addWidget(self.filter_severity)

        layout.addWidget(QLabel("Site Context Summary"))
        self.context_summary = QTextEdit("No run yet")
        self.context_summary.setReadOnly(True)
        layout.addWidget(self.context_summary)
        return box

    def _placeholder(self, text: str) -> QWidget:
        box = QWidget()
        l = QVBoxLayout(box)
        l.addWidget(QLabel(text))
        return box

    def _wire_events(self) -> None:
        self.start_btn.clicked.connect(self._start)
        self.pause_btn.clicked.connect(self._pause_or_resume)
        self.stop_btn.clicked.connect(self._stop)
        self.export_btn.clicked.connect(self._export)

    def _switch_module(self, row: int) -> None:
        self.module_stack.setCurrentIndex(row)

    def _start(self) -> None:
        self.pages_model.reset_rows()
        self.issues_model.reset_rows()
        self.sections_model.reset_rows()
        self.templates_model.reset_rows()
        self.clusters_model.reset_rows()
        self.event_cache.clear()
        self.live_feed_dashboard.clear()
        self.live_feed_crawl.clear()
        self.logs_view.clear()
        self.status_label.setText("Status: running")
        self.controller.start(CrawlConfig(start_url=self.start_url_input.text().strip(), max_pages=500))

    def _pause_or_resume(self) -> None:
        if self.pause_btn.text() == "Pause":
            self.controller.pause()
            self.pause_btn.setText("Resume")
            self.status_label.setText("Status: paused")
        else:
            self.controller.resume()
            self.pause_btn.setText("Pause")
            self.status_label.setText("Status: running")

    def _stop(self) -> None:
        self.controller.stop()
        self.status_label.setText("Status: stopping")

    def _export(self) -> None:
        path = export_all_csv(self.db, output_dir="exports_output")
        self.statusBar().showMessage(f"CSV exported to {path}")

    def _on_page_batch(self, batch: list[dict]) -> None:
        rows = [[r["url"], r["status"], r["depth"], r["discovered"]] for r in batch]
        self.pages_model.add_batch(rows)
        if batch:
            latest = batch[-1]
            self.current_url_label.setText(f"Current URL: {latest['url']}")
            self.progress_label.setText(f"Progress: {self.pages_model.rowCount()} pages")
            self.pages_label.setText(f"Pages Crawled: {self.pages_model.rowCount()}")
            discovered = sum((r[3] for r in self.pages_model.rows), 0)
            self.discovered_label.setText(f"Discovered Links: {discovered}")

    def _on_event_batch(self, events: list[dict]) -> None:
        for ev in events:
            line = f"[{ev.get('status','-')}] {ev['message']}"
            self.event_cache.appendleft(line)
            self.live_feed_dashboard.insertPlainText(line + "\n")
            self.live_feed_crawl.insertPlainText(line + "\n")
            self.logs_view.insertPlainText(line + "\n")
        if len(self.event_cache) > 200:
            self.event_cache = deque(list(self.event_cache)[:200], maxlen=200)

    def _on_finished(self, payload: dict) -> None:
        self.active_run_id = payload["run_id"]
        self.pause_btn.setText("Pause")
        self.status_label.setText("Status: finished")
        self.health_label.setText(f"Health Score: {payload['health_score']}")
        self.elapsed_label.setText(f"Elapsed: {payload['elapsed']}s")
        issues = payload.get("issues", {})
        self.severity_label.setText(
            "Critical/High/Medium/Low: "
            f"{issues.get('critical',0)} / {issues.get('high',0)} / {issues.get('medium',0)} / {issues.get('low',0)}"
        )
        self._load_issue_rows(payload)
        self._load_structure_rows()
        self._load_site_context(payload["run_id"])

    def _on_error(self, message: str) -> None:
        self.status_label.setText("Status: error")
        self.logs_view.append(f"ERROR: {message}")

    def _load_issue_rows(self, payload: dict) -> None:
        rows = []
        for sev, count in payload.get("issues", {}).items():
            rows.append([sev, "summary", "-", f"{count} issues"])
        self.issues_model.add_batch(rows)

    def _load_structure_rows(self) -> None:
        sections = {}
        templates = {}
        clusters = {"parameter urls": 0, "malformed url": 0, "redirect": 0, "noindex": 0}
        for row in self.pages_model.rows:
            url = row[0]
            parts = url.split("/")
            section = parts[3] if len(parts) > 3 and parts[3] else "/"
            sections[section] = sections.get(section, 0) + 1
            template = "html" if "text/html" in str(row[1]) else "unknown"
            templates[template] = templates.get(template, 0) + 1
            if "?" in url:
                clusters["parameter urls"] += 1
        self.sections_model.add_batch([[k, v] for k, v in sorted(sections.items())])
        self.templates_model.add_batch([[k, v] for k, v in sorted(templates.items())])
        self.clusters_model.add_batch([[k, v] for k, v in clusters.items()])

    def _load_site_context(self, run_id: int) -> None:
        cms = CmsSignalsRepo(self.db).aggregate(run_id)
        if cms:
            top = cms[0]
            self.cms_label.setText(f"CMS: {top['detector']}")
            self.site_context_cms.setText(top["detector"])
            self.site_context_conf.setText(str(top["confidence"]))
            self.site_context_signals.setText(", ".join([f"{item['detector']}:{item['confidence']}" for item in cms[:3]])
            )
        host = self.start_url_input.text().strip()
        self.site_context_host.setText(host)
        self.site_context_canonical.setText(host)
        self.site_context_robots.setText("unknown")
        self.context_summary.setPlainText(
            f"Run: {run_id}\nCMS: {self.site_context_cms.text()}\nHost: {host}\nMode: fast"
        )

    def _inspect_from_model(self, model: SimpleTableModel, row_idx: int) -> None:
        if row_idx < 0 or row_idx >= len(model.rows):
            return
        row = model.rows[row_idx]
        self.inspector.setPlainText(" | ".join([str(x) for x in row]))
