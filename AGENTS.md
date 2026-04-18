# AGENTS

## Scope
This file applies to the entire repository.

## Implementation rules
- Keep architecture modular by domain (`ui`, `core`, `storage`, `exporters`, `adapters`).
- UI thread must only render; crawl logic must stay in worker/background modules.
- Persist crawl entities incrementally into SQLite.
- Use batch UI updates with signals and timers.
- Windows-first behavior should stay primary in docs and run scripts.
