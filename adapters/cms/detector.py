from __future__ import annotations


def detect_basic_cms(url: str, html: str, headers: dict[str, str]) -> list[dict]:
    signals: list[dict] = []
    body = html.lower()
    server = headers.get("server", "").lower()

    if "wp-content" in body or "wordpress" in body:
        signals.append(_signal(url, "WordPress", "html", "wp-content", "present", 0.85))
    if "woocommerce" in body or "wc-ajax" in body:
        signals.append(_signal(url, "WooCommerce", "html", "woocommerce", "present", 0.82))
    if "cdn.shopify.com" in body or "shopify" in server:
        signals.append(_signal(url, "Shopify", "html", "shopify", "present", 0.9))
    return signals


def _signal(url: str, detector: str, key: str, signal_key: str, signal_value: str, confidence: float) -> dict:
    return {
        "url": url,
        "detector": detector,
        "signal_key": f"{key}:{signal_key}",
        "signal_value": signal_value,
        "confidence": confidence,
    }
