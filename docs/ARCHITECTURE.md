# Architecture (V1 Foundation)

## Modules
- `app/`: python entrypoint.
- `ui/`: Qt Widgets shell, module views, table models, theme.
- `core/`: crawl logic, URL normalization, worker/controller, health scoring.
- `storage/`: SQLite schema + repositories.
- `exporters/`: CSV exporters.
- `adapters/cms/`: CMS fingerprint detectors.
- `docs/`: architecture, requirements, test plan.

## Threading model
- UI thread: rendering + user interactions.
- Crawl thread: `QThread` + `CrawlWorker`.
- Data flow: worker emits signals -> controller batches updates -> UI refreshes by timer.

## Persistence model
Incremental SQLite writes for:
- pages
- links
- assets
- issues
- events
- runs
- cms_signals

## Current crawl mode
- Fast Crawl only (no rendered mode in V1).
