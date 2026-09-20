"""Protection of the public API (TZ §21): client address behind the website proxy,
per-IP rate limiting on the cache, honeypot fields. No third-party services — rule 12."""

from __future__ import annotations

import ipaddress
import logging

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest
from ninja.errors import HttpError

log = logging.getLogger(__name__)

HONEYPOT_FIELD = "website"


def client_ip(request: HttpRequest) -> str:
    """The address `PUBLIC_TRUSTED_PROXIES` hops from the right of X-Forwarded-For
    (the proxies we run append theirs); anything the client wrote further left is
    ignored. Falls back to REMOTE_ADDR."""
    hops = int(getattr(settings, "PUBLIC_TRUSTED_PROXIES", 0))
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if hops > 0 and forwarded:
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if len(parts) >= hops:
            return parts[-hops]
    return request.META.get("REMOTE_ADDR", "") or "unknown"


def rate_key(ip: str) -> str:
    """IPv6 is keyed by its /64 so one subscriber cannot rotate through a prefix."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if isinstance(address, ipaddress.IPv6Address):
        return str(ipaddress.ip_network(f"{address}/64", strict=False))
    return str(address)


def enforce_rate_limit(request: HttpRequest, bucket: str = "write") -> None:
    """Raise 429 (with Retry-After) past `limit` hits per `window` seconds per client.
    Fails open with a log line when the cache is unreachable."""
    limit, window = settings.PUBLIC_RATE_LIMITS[bucket]
    key = f"website:rl:{bucket}:{rate_key(client_ip(request))}"
    try:
        if cache.add(key, 1, window):
            return
        count = cache.incr(key)
    except Exception as exc:  # cache down: never block real customers
        log.warning("rate limit unavailable: %s", exc)
        return
    if count > limit:
        raise HttpError(429, "too many requests")


def is_honeypot_filled(payload_value: str | None) -> bool:
    return bool(payload_value and payload_value.strip())


def retry_after(bucket: str = "write") -> int:
    return settings.PUBLIC_RATE_LIMITS[bucket][1]
