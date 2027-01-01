"""Shared trusted-proxy CIDR validation and forwarded-header resolution utilities.

Security invariants (SEC-04 / D-08 / D-09):
- Wildcard '*' in TRUSTED_PROXY_IPS is strictly rejected (fails closed to []).
- Forwarded headers (X-Forwarded-For, X-Forwarded-Proto, X-Forwarded-Host) are
  honored ONLY when TRUST_PROXY_HEADERS is enabled AND request.client.host matches
  an explicitly configured IP/CIDR allowlist.
- X-Forwarded-For is walked right-to-left to resist client-injected spoofing.
"""

import ipaddress
import os
from typing import List, Optional, Union
from fastapi import Request

from core.config import settings

IPNetwork = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]


def _is_trust_proxy_headers_enabled() -> bool:
    if bool(getattr(settings, "TRUST_PROXY_HEADERS", False)):
        return True
    return os.environ.get("TRUST_PROXY_HEADERS", "").strip().lower() in ("1", "true")


def _get_raw_trusted_proxy_ips() -> str:
    settings_raw = str(getattr(settings, "TRUSTED_PROXY_IPS", "") or "").strip()
    env_raw = str(os.environ.get("TRUSTED_PROXY_IPS", "") or "").strip()

    # Fail closed if wildcard '*' appears in either source
    for candidate in (settings_raw, env_raw):
        if candidate and "*" in [tok.strip() for tok in candidate.split(",")]:
            return "*"
    return settings_raw or env_raw


def parse_trusted_proxy_networks(raw_value: Optional[str]) -> List[IPNetwork]:
    """Parse a comma-separated IP/CIDR allowlist into network objects.

    If any entry is wildcard '*', fails closed by returning an empty list.
    Malformed individual entries are ignored.
    """
    if not raw_value:
        return []

    tokens = [tok.strip() for tok in str(raw_value).split(",") if tok.strip()]
    if not tokens or "*" in tokens:
        return []

    networks: List[IPNetwork] = []
    for token in tokens:
        try:
            networks.append(ipaddress.ip_network(token, strict=False))
        except ValueError:
            continue
    return networks


def is_trusted_proxy_peer(request: Optional[Request]) -> bool:
    """Return True iff proxy header trust is enabled and peer IP is in TRUSTED_PROXY_IPS."""
    if request is None or not _is_trust_proxy_headers_enabled():
        return False

    networks = parse_trusted_proxy_networks(_get_raw_trusted_proxy_ips())
    if not networks:
        return False

    client = getattr(request, "client", None)
    peer_host = getattr(client, "host", None) if client is not None else None
    if not peer_host:
        return False

    try:
        peer_ip = ipaddress.ip_address(str(peer_host).strip())
    except ValueError:
        return False

    return any(peer_ip in net for net in networks)


def get_client_ip(request: Optional[Request]) -> str:
    """Resolve the client IP address using right-to-left X-Forwarded-For hop-walking."""
    client = getattr(request, "client", None) if request is not None else None
    peer_host = getattr(client, "host", None) if client is not None else None
    peer_ip_str = str(peer_host).strip() if peer_host else "127.0.0.1"

    if request is None or not is_trusted_proxy_peer(request):
        return peer_ip_str

    headers = getattr(request, "headers", None)
    forwarded = headers.get("x-forwarded-for") if headers is not None else None
    if not forwarded or not str(forwarded).strip():
        return peer_ip_str

    hops = [h.strip() for h in str(forwarded).split(",") if h.strip()]
    if not hops:
        return peer_ip_str

    networks = parse_trusted_proxy_networks(_get_raw_trusted_proxy_ips())
    if not networks:
        return peer_ip_str

    parsed_hops = []
    for hop in reversed(hops):
        try:
            hop_ip = ipaddress.ip_address(hop)
        except ValueError:
            # Fail closed on malformed forwarded hop
            return peer_ip_str
        parsed_hops.append(hop_ip)
        if not any(hop_ip in net for net in networks):
            return str(hop_ip)

    # All hops were valid and within trusted proxy networks; return leftmost valid hop
    return str(parsed_hops[-1])


def get_forwarded_proto(request: Optional[Request]) -> str:
    """Return X-Forwarded-Proto if peer is trusted, otherwise request.url.scheme."""
    fallback = "http"
    if request is not None:
        url = getattr(request, "url", None)
        if url is not None and getattr(url, "scheme", None):
            fallback = str(url.scheme).strip().lower()

    if request is not None and is_trusted_proxy_peer(request):
        headers = getattr(request, "headers", None)
        raw_proto = headers.get("x-forwarded-proto") if headers is not None else None
        if raw_proto:
            candidate = str(raw_proto).split(",")[0].strip().lower()
            if candidate in ("http", "https"):
                return candidate

    return fallback


def get_forwarded_host(request: Optional[Request]) -> str:
    """Return X-Forwarded-Host if peer is trusted, otherwise Host header or url hostname."""
    if request is not None and is_trusted_proxy_peer(request):
        headers = getattr(request, "headers", None)
        raw_host = headers.get("x-forwarded-host") if headers is not None else None
        if raw_host:
            candidate = str(raw_host).split(",")[0].strip()
            if candidate:
                return candidate

    if request is not None:
        headers = getattr(request, "headers", None)
        if headers is not None:
            host_header = headers.get("host")
            if host_header and str(host_header).strip():
                return str(host_header).strip()
        url = getattr(request, "url", None)
        if url is not None and getattr(url, "hostname", None):
            return str(url.hostname).strip()

    return ""
