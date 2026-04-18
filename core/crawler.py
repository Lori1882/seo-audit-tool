from __future__ import annotations

from collections import deque
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from adapters.cms.detector import detect_basic_cms
from core.url_tools import is_internal, normalize_host, normalize_url
from storage.repositories import AssetsRepo, CmsSignalsRepo, EventsRepo, IssuesRepo, LinksRepo, PagesRepo


class LinkAssetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, bool]] = []
        self.assets: list[tuple[str, str]] = []
        self.canonical: str | None = None
        self.noindex = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            rel = (a.get("rel") or "").lower()
            self.links.append((a["href"], "nofollow" in rel))
        if tag == "img" and a.get("src"):
            self.assets.append((a["src"], "image"))
        if tag == "script" and a.get("src"):
            self.assets.append((a["src"], "script"))
        if tag == "link" and a.get("href"):
            rel = (a.get("rel") or "").lower()
            if "canonical" in rel:
                self.canonical = a["href"]
            if any(x in rel for x in ["stylesheet", "icon", "preload"]):
                self.assets.append((a["href"], "link"))
        if tag == "meta":
            name = (a.get("name") or "").lower()
            content = (a.get("content") or "").lower()
            if name == "robots" and "noindex" in content:
                self.noindex = True


@dataclass(slots=True)
class CrawlResult:
    pages: int
    links: int


class FastCrawler:
    def __init__(
        self,
        run_id: int,
        pages_repo: PagesRepo,
        links_repo: LinksRepo,
        issues_repo: IssuesRepo,
        events_repo: EventsRepo,
        cms_repo: CmsSignalsRepo,
        assets_repo: AssetsRepo,
        max_pages: int = 1000,
    ) -> None:
        self.run_id = run_id
        self.pages_repo = pages_repo
        self.links_repo = links_repo
        self.issues_repo = issues_repo
        self.events_repo = events_repo
        self.cms_repo = cms_repo
        self.assets_repo = assets_repo
        self.max_pages = max_pages

    def _fetch(self, url: str) -> tuple[int, str, str, dict[str, str], str]:
        req = Request(url, headers={"User-Agent": "SEOAuditDesktop/0.1"})
        resp = urlopen(req, timeout=10)
        status = getattr(resp, "status", 200)
        body = resp.read().decode("utf-8", errors="ignore")
        content_type = resp.headers.get("Content-Type", "")
        headers = {k.lower(): v for k, v in resp.headers.items()}
        final_url = getattr(resp, "url", url)
        return status, body, content_type, headers, final_url

    def parse_sitemaps(self, root_url: str) -> list[str]:
        out: list[str] = []
        queue = deque([root_url.rstrip("/") + "/sitemap.xml"])
        seen = set()
        while queue and len(out) < 500:
            sm = queue.popleft()
            if sm in seen:
                continue
            seen.add(sm)
            try:
                xml = urlopen(Request(sm, headers={"User-Agent": "SEOAuditDesktop/0.1"}), timeout=8).read()
                root = ElementTree.fromstring(xml)
                tag = root.tag.lower()
                if tag.endswith("sitemapindex"):
                    for node in root.iter():
                        if node.tag.lower().endswith("loc") and node.text:
                            queue.append(node.text.strip())
                else:
                    for node in root.iter():
                        if node.tag.lower().endswith("loc") and node.text:
                            out.append(node.text.strip())
            except Exception:
                self.events_repo.add(
                    {
                        "run_id": self.run_id,
                        "event_type": "sitemap",
                        "message": "sitemap parse failed",
                        "payload": sm,
                    }
                )
        return out

    def crawl(self, start_url: str, is_paused, is_stopped, on_page=None, on_event=None) -> CrawlResult:
        root_host = normalize_host(urlparse(start_url).netloc)
        frontier = deque([(start_url, 0)])
        seen: set[str] = set()
        total_links = 0

        for seed in self.parse_sitemaps(start_url):
            normalized = normalize_url(start_url, seed)
            if normalized and normalized not in seen and is_internal(normalized, root_host):
                frontier.append((normalized, 0))

        while frontier and len(seen) < self.max_pages:
            if is_stopped():
                break
            while is_paused() and not is_stopped():
                time.sleep(0.05)

            raw_url, depth = frontier.popleft()
            normalized = normalize_url(start_url, raw_url)
            if not normalized:
                continue
            if normalized in seen:
                continue
            if not is_internal(normalized, root_host):
                continue
            seen.add(normalized)

            if "add-to-cart" in normalized:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "add_to_cart_urls", "severity": "medium", "url": normalized, "source_url": None, "details": "pattern add-to-cart"})

            if "?" in normalized:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "parameter_urls", "severity": "low", "url": normalized, "source_url": None, "details": "contains query parameter"})

            try:
                status, body, content_type, headers, final_url = self._fetch(normalized)
            except Exception as exc:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "broken_internal_links", "severity": "high", "url": normalized, "source_url": None, "details": str(exc)})
                continue

            if final_url != normalized:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "redirect_pages", "severity": "medium", "url": normalized, "source_url": None, "details": f"redirected to {final_url}"})
                if any(final_url in x for x in seen):
                    self.issues_repo.add({"run_id": self.run_id, "issue_type": "redirect_chains", "severity": "medium", "url": normalized, "source_url": None, "details": "basic redirect chain suspect"})

            parser = LinkAssetParser()
            parser.feed(body)
            canonical = normalize_url(normalized, parser.canonical or "") if parser.canonical else None

            if parser.canonical is None:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "missing_canonical", "severity": "medium", "url": normalized, "source_url": None, "details": "no canonical link tag"})
            elif canonical and canonical != normalized:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "canonical_mismatch", "severity": "high", "url": normalized, "source_url": None, "details": f"canonical={canonical}"})

            if parser.noindex:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "noindex_pages", "severity": "medium", "url": normalized, "source_url": None, "details": "meta robots noindex"})

            if status >= 500:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "5xx_pages", "severity": "critical", "url": normalized, "source_url": None, "details": f"HTTP {status}"})
            elif status >= 400:
                self.issues_repo.add({"run_id": self.run_id, "issue_type": "4xx_pages", "severity": "high", "url": normalized, "source_url": None, "details": f"HTTP {status}"})

            self.pages_repo.upsert(
                {
                    "run_id": self.run_id,
                    "url": raw_url,
                    "normalized_url": normalized,
                    "host": root_host,
                    "status_code": status,
                    "title": None,
                    "content_type": content_type,
                    "canonical_url": canonical,
                    "noindex": 1 if parser.noindex else 0,
                    "depth": depth,
                    "fetched_at": None,
                }
            )

            cms_signals = detect_basic_cms(normalized, body, headers)
            if cms_signals:
                self.cms_repo.add_many([{"run_id": self.run_id, **s} for s in cms_signals])

            link_rows = []
            for href, nofollow in parser.links:
                target = normalize_url(normalized, href)
                if not target:
                    self.issues_repo.add({"run_id": self.run_id, "issue_type": "malformed_urls", "severity": "low", "url": normalized, "source_url": normalized, "details": f"href={href}"})
                    continue
                link_rows.append(
                    {
                        "run_id": self.run_id,
                        "source_url": normalized,
                        "target_url": href,
                        "normalized_target": target,
                        "anchor_text": "",
                        "nofollow": 1 if nofollow else 0,
                    }
                )
                if is_internal(target, root_host) and target not in seen:
                    frontier.append((target, depth + 1))
            self.links_repo.add_many(link_rows)
            total_links += len(link_rows)

            asset_rows = []
            for raw_asset, asset_type in parser.assets:
                asset_norm = normalize_url(normalized, raw_asset)
                asset_status = None
                if not asset_norm:
                    self.issues_repo.add({"run_id": self.run_id, "issue_type": "broken_assets", "severity": "low", "url": normalized, "source_url": normalized, "details": raw_asset})
                asset_rows.append(
                    {
                        "run_id": self.run_id,
                        "page_url": normalized,
                        "asset_url": raw_asset,
                        "normalized_asset": asset_norm,
                        "asset_type": asset_type,
                        "status_code": asset_status,
                    }
                )
            self.assets_repo.add_many(asset_rows)

            self.events_repo.add({"run_id": self.run_id, "event_type": "crawl_page", "message": f"crawled {normalized}", "payload": str(status)})
            if on_event:
                on_event({"type": "crawl_page", "message": normalized, "status": status})
            if on_page:
                on_page({"url": normalized, "status": status, "depth": depth, "discovered": len(link_rows)})

        return CrawlResult(pages=len(seen), links=total_links)
