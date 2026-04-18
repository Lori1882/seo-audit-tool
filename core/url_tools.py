from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gclid", "fbclid"}


def ensure_start_url(url: str) -> str:
    candidate = url.strip()
    if not candidate:
        return "https://example.com"
    if "//" not in candidate:
        candidate = f"https://{candidate}"
    parsed = urlparse(candidate)
    if not parsed.netloc and parsed.path:
        candidate = f"https://{parsed.path}"
    return candidate


def normalize_host(host: str) -> str:
    return host.lower().removeprefix("www.")


def normalize_url(base_url: str, href: str) -> str | None:
    if not href:
        return None
    absolute = urljoin(base_url, href.strip())
    parsed = urlparse(absolute)
    if parsed.scheme not in {"http", "https"}:
        return None
    query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k not in TRACKING_PARAMS]
    normalized = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=normalize_host(parsed.netloc),
        path=parsed.path or "/",
        query=urlencode(sorted(query)),
        fragment="",
    )
    return urlunparse(normalized)


def is_internal(url: str, root_host: str) -> bool:
    parsed = urlparse(url)
    return normalize_host(parsed.netloc) == root_host
