# SEO Audit Desktop (V1 Foundation, Windows-first)

A stable-foundation local desktop SEO crawler/site audit app built with PySide6 + SQLite.

## Tech stack
- GUI: PySide6 / Qt Widgets
- Tables: QTableView + Model/View
- Storage: SQLite (`sqlite3`)
- Background crawl: QThread + worker + signals/slots
- Packaging prep: PyInstaller one-folder ready (not bundled yet)
- Crawl mode in V1: **Fast Crawl only**

## Repository structure
- `app/`
- `ui/`
- `core/`
- `storage/`
- `exporters/`
- `adapters/cms/`
- `docs/`
- `tests/`
- `assets/`

## Implemented V1 foundation
- App boots from `python -m app.main`
- Desktop shell:
  - left nav
  - center workspace
  - right controls/context
  - bottom inspector
- Start / Pause / Stop
- Fast crawl mode
- URL input normalization and host normalization
- Link discovery (`<a>` + relative links)
- sitemap.xml + sitemap index baseline parsing
- CMS detection (WordPress / WooCommerce / Shopify)
- Basic issue classification
- Incremental SQLite writes (pages/links/issues/events/assets/runs/cms_signals)
- CSV export (pages/links/issues)
- Batched UI refresh (timer) to keep UI responsive

## How to run
```bash
python -m app.main
```

## How to test
```bash
python -m unittest discover -s tests -v
```

Optional syntax check:
```bash
python -m py_compile $(rg --files -g '*.py')
```

## Notes
- Rendered crawl mode (Playwright) is intentionally deferred.
- Crawl map and advanced integrations are intentionally deferred.


## CI workflows
- `.github/workflows/python-check.yml`: syntax + unit tests
- `.github/workflows/windows-smoke.yml`: import entrypoint, create Qt window, crawl+export smoke


## Delivery status
- V1 foundation code is present in this branch for PR submission.
