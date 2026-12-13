"""Controlled live RSS fetcher.

HTTPS only; exact feed host only; DNS answers must all be globally routable;
connects to the validated IP while preserving TLS hostname verification;
redirects and proxies are disabled; bounded response size and timeout.
"""
from __future__ import annotations
import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urlsplit


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, hostname: str, ip: str, timeout: float):
        super().__init__(hostname, port=443, timeout=timeout, context=ssl.create_default_context())
        self._validated_ip = ip

    def connect(self):
        raw = socket.create_connection((self._validated_ip, 443), self.timeout)
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def _public_addresses(host: str) -> list[str]:
    try:
        records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError(f"Feed host DNS resolution failed: {host}") from exc
    addresses = sorted({record[4][0] for record in records})
    if not addresses:
        raise ValueError("Feed host has no address records")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise ValueError("Feed host resolves to a non-public IP address")
    return addresses


def fetch_reviewed_feed(connection, feed_id: str, timeout: float = 8.0,
                        max_bytes: int = 1_000_000) -> str:
    """Fetch the exact HTTPS URL registered for an active, reviewed feed."""
    if not 1 <= timeout <= 20:
        raise ValueError("timeout must be between 1 and 20 seconds")
    if not 1 <= max_bytes <= 2_000_000:
        raise ValueError("max_bytes must be between 1 and 2,000,000")
    row = connection.execute(
        "SELECT feed_url,status,active FROM feed_registry WHERE feed_id=?", (feed_id,)
    ).fetchone()
    if row is None:
        raise KeyError(f"Unknown feed: {feed_id}")
    if row["status"] != "REVIEWED" or row["active"] != 1:
        raise ValueError("Feed must be active and human-reviewed before fetching")
    parsed = urlsplit(row["feed_url"])
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Live feed fetch requires an HTTPS URL without credentials")
    if parsed.port not in (None, 443):
        raise ValueError("Only the standard HTTPS port is allowed")
    host = parsed.hostname.encode("idna").decode("ascii").lower()
    addresses = _public_addresses(host)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    conn = _PinnedHTTPSConnection(host, addresses[0], timeout)
    try:
        conn.request("GET", path, headers={
            "Host": host, "User-Agent": "PlanetTodayResearch/1.0",
            "Accept": "application/rss+xml, application/xml, text/xml",
            "Connection": "close",
        })
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Feed server returned HTTP {response.status}; redirects are not followed")
        content_type = (response.getheader("Content-Type") or "").lower()
        if not any(kind in content_type for kind in ("xml", "rss", "text/plain", "application/octet-stream")):
            raise ValueError(f"Unexpected feed content type: {content_type or 'missing'}")
        declared = response.getheader("Content-Length")
        if declared and int(declared) > max_bytes:
            raise ValueError("Feed response exceeds configured size limit")
        body = response.read(max_bytes + 1)
        if len(body) > max_bytes:
            raise ValueError("Feed response exceeds configured size limit")
        try:
            return body.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Feed must be valid UTF-8 XML") from exc
    finally:
        conn.close()
