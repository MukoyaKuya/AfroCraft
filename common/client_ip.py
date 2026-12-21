"""Trusted client IP extraction for inbound requests."""

from __future__ import annotations

import ipaddress
import logging

from django.conf import settings

logger = logging.getLogger(__name__)


def _parse_ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(value.strip())
    except ValueError:
        return None


def _is_trusted_proxy(addr: str, trusted: tuple[str, ...]) -> bool:
    ip = _parse_ip(addr)
    if ip is None:
        return False

    for entry in trusted:
        if "/" in entry:
            try:
                if ip in ipaddress.ip_network(entry, strict=False):
                    return True
            except ValueError:
                logger.debug("Ignoring invalid TRUSTED_PROXY_IPS network: %s", entry)
            continue
        if ip == _parse_ip(entry):
            return True
    return False


def get_client_ip(request, *, default: str = "0.0.0.0") -> str:
    """
    Return the client IP address.

    X-Forwarded-For / CF-Connecting-IP are only trusted when the immediate peer
    (REMOTE_ADDR) is listed in settings.TRUSTED_PROXY_IPS. This prevents clients
    from spoofing their IP by sending a forged header directly.
    """
    if request is None:
        return default

    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip()
    if not remote_addr:
        return default

    trusted = getattr(settings, "TRUSTED_PROXY_IPS", ())
    if not _is_trusted_proxy(remote_addr, trusted):
        return remote_addr

    # Cloudflare restores the visitor IP in CF-Connecting-IP when orange-clouded.
    if getattr(settings, "BEHIND_CLOUDFLARE", False):
        cf_ip = (request.META.get("HTTP_CF_CONNECTING_IP") or "").strip()
        if cf_ip and _parse_ip(cf_ip) is not None:
            return cf_ip

    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if not forwarded_for:
        return remote_addr

    client_ip = forwarded_for.split(",")[0].strip()
    if _parse_ip(client_ip) is None:
        return remote_addr
    return client_ip
