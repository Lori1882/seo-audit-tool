from __future__ import annotations

import time
from dataclasses import dataclass
from threading import Event

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from core.crawler import FastCrawler
from core.health_score import calculate_health_score
from core.url_tools import ensure_start_url
from storage.database import Database
from storage.repositories import (
    AssetsRepo,
    CmsSignalsRepo,
    EventsRepo,
    IssuesRepo,
    LinksRepo,
    PagesRepo,
    RunRecord,
    RunsRepo,
)


@dataclass(slots=True)
class CrawlConfig:
    start_url: str
    max_pages: int = 1000


class CrawlWorker(QObject):
    page_discovered = Signal(dict)
    event_created = Signal(dict)
    crawl_finished = Signal(dict)
    crawl_error = Signal(str)

    def __init__(self, db: Database, config: CrawlConfig, paused: Event, stopped: Event) -> None:
        super().__init__()
        self.db = db
        self.config = config
        self.paused = paused
        self.stopped = stopped

    def run(self) -> None:
        run_id = -1
        try:
            start_url = ensure_start_url(self.config.start_url)
            runs_repo = RunsRepo(self.db)
            issues_repo = IssuesRepo(self.db)
            run_id = runs_repo.create(RunRecord(root_url=start_url, mode="fast"))
            crawler = FastCrawler(
                run_id=run_id,
                pages_repo=PagesRepo(self.db),
                links_repo=LinksRepo(self.db),
                issues_repo=issues_repo,
                events_repo=EventsRepo(self.db),
                cms_repo=CmsSignalsRepo(self.db),
                assets_repo=AssetsRepo(self.db),
                max_pages=self.config.max_pages,
            )
            t0 = time.time()
            result = crawler.crawl(
                start_url,
                is_paused=self.paused.is_set,
                is_stopped=self.stopped.is_set,
                on_page=self.page_discovered.emit,
                on_event=self.event_created.emit,
            )
            runs_repo.finish(run_id, status="stopped" if self.stopped.is_set() else "finished")
            issues = issues_repo.fetch_summary(run_id)
            health_score = calculate_health_score(issues, pages_crawled=result.pages)
            self.crawl_finished.emit(
                {
                    "run_id": run_id,
                    "pages": result.pages,
                    "links": result.links,
                    "elapsed": round(time.time() - t0, 2),
                    "issues": issues,
                    "health_score": health_score,
                }
            )
        except Exception as exc:
            if run_id > 0:
                RunsRepo(self.db).finish(run_id, status="error")
            self.crawl_error.emit(str(exc))


class CrawlController(QObject):
    page_batch_ready = Signal(list)
    event_batch_ready = Signal(list)
    crawl_finished = Signal(dict)
    crawl_error = Signal(str)

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.thread: QThread | None = None
        self.worker: CrawlWorker | None = None
        self.pending_pages: list[dict] = []
        self.pending_events: list[dict] = []
        self.max_events_cache = 300

        self.paused = Event()
        self.stopped = Event()

        self.flush_timer = QTimer(self)
        self.flush_timer.setInterval(400)
        self.flush_timer.timeout.connect(self._flush)

    def start(self, config: CrawlConfig) -> None:
        self.paused.clear()
        self.stopped.clear()
        self.pending_pages.clear()
        self.pending_events.clear()

        self.thread = QThread()
        self.worker = CrawlWorker(self.db, config, self.paused, self.stopped)
        self.worker.moveToThread(self.thread)

        self.thread.started.connect(self.worker.run)
        self.worker.page_discovered.connect(self._collect_page)
        self.worker.event_created.connect(self._collect_event)
        self.worker.crawl_finished.connect(self._on_finished)
        self.worker.crawl_error.connect(self.crawl_error.emit)
        self.worker.crawl_finished.connect(self.thread.quit)
        self.worker.crawl_error.connect(self.thread.quit)

        self.flush_timer.start()
        self.thread.start()

    def pause(self) -> None:
        self.paused.set()

    def resume(self) -> None:
        self.paused.clear()

    def stop(self) -> None:
        self.stopped.set()
        self.paused.clear()

    def _collect_page(self, payload: dict) -> None:
        self.pending_pages.append(payload)

    def _collect_event(self, payload: dict) -> None:
        self.pending_events.insert(0, payload)
        if len(self.pending_events) > self.max_events_cache:
            self.pending_events = self.pending_events[: self.max_events_cache]

    def _flush(self) -> None:
        if self.pending_pages:
            batch = self.pending_pages[:]
            self.pending_pages.clear()
            self.page_batch_ready.emit(batch)
        if self.pending_events:
            batch_events = self.pending_events[:]
            self.pending_events.clear()
            self.event_batch_ready.emit(batch_events)

    def _on_finished(self, payload: dict) -> None:
        self._flush()
        self.flush_timer.stop()
        self.crawl_finished.emit(payload)
