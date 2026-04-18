# Product Requirements (V1)

## Goals
1. App boots reliably on Windows-first environment.
2. Desktop shell with left nav / center workspace / right controls / bottom inspector.
3. Fast crawl mode that can discover multiple pages.
4. Start / Pause / Stop controls without UI freeze.
5. Incremental persistence to SQLite.
6. CSV export for pages/links/issues.

## V1 Features
- URL input normalization (e.g. `example.com` -> `https://example.com`).
- Host normalization.
- Internal link extraction from HTML anchors.
- Basic sitemap + sitemap index parsing.
- Basic CMS detection: WordPress / WooCommerce / Shopify.
- Basic issue classes (4xx/5xx/redirect/canonical/noindex/parameter/malformed/add-to-cart/broken asset).
- Dashboard summary + live event feed.
- Structure module with Sections/Templates/Clusters baseline.

## Deferred after V1
- Rendered crawl mode
- Crawl map rendering
- GSC import
- log analysis
- installer/update system
