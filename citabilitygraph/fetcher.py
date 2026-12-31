"""Strict anti-SSRF HTTPS public URL fetcher."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

from .config import ALLOWED_CONTENT_TYPES, FETCH_TIMEOUT_SECONDS, MAX_CONTENT_CHARS, MAX_FETCH_BYTES


class FetchSecurityError(ValueError):
    """Raised when a URL violates anti-SSRF or content policy rules."""


def _is_ip_allowed(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return False

    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    return not (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    )


def validate_public_https_url(url: str) -> str:
    """Validate URL scheme, credentials, host, and resolved public IP addresses."""
    cleaned = url.strip()
    if not cleaned:
        raise FetchSecurityError("URL cannot be empty.")

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() != "https":
        raise FetchSecurityError("Only https:// public URLs are allowed.")
    if parsed.username or parsed.password:
        raise FetchSecurityError("URLs containing embedded credentials are blocked.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise FetchSecurityError("URL must include a valid hostname.")
    if hostname in {"localhost", "metadata.google.internal"} or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise FetchSecurityError(f"Host '{hostname}' is blocked by anti-SSRF policy.")

    # Reject literal private/loopback IP addresses immediately before DNS.
    try:
        ipaddress.ip_address(hostname)
        if not _is_ip_allowed(hostname):
            raise FetchSecurityError(f"IP address '{hostname}' is not a public routable address.")
    except ValueError:
        pass

    port = parsed.port or 443
    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise FetchSecurityError(f"Could not resolve hostname '{hostname}'.") from exc

    resolved_ips = {info[4][0] for info in addr_infos if info and info[4]}
    if not resolved_ips:
        raise FetchSecurityError(f"Hostname '{hostname}' did not resolve to any IP address.")

    for ip_str in resolved_ips:
        if not _is_ip_allowed(ip_str):
            raise FetchSecurityError(f"Resolved IP '{ip_str}' for '{hostname}' is blocked by anti-SSRF policy.")

    return cleaned


def fetch_public_page(url: str) -> tuple[str, str]:
    """Fetch a public HTTPS page safely with redirects disabled and a 512 KB cap."""
    safe_url = validate_public_https_url(url)

    try:
        with httpx.Client(
            follow_redirects=False,
            timeout=FETCH_TIMEOUT_SECONDS,
            headers={
                "User-Agent": "citabilitygraph/0.1 (+https://github.com/alexandrmotologa/citabilitygraph)",
                "Accept": "text/html,text/markdown,text/plain;q=0.9",
            },
        ) as client:
            with client.stream("GET", safe_url) as response:
                if 300 <= response.status_code < 400:
                    raise FetchSecurityError("Redirects are disabled by anti-SSRF policy. Provide the final https:// URL.")
                if response.status_code >= 400:
                    raise FetchSecurityError(f"Target server returned HTTP {response.status_code}.")

                content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if content_type not in ALLOWED_CONTENT_TYPES:
                    raise FetchSecurityError(
                        f"Unsupported Content-Type '{content_type or 'unknown'}'. Expected HTML, Markdown, or plain text."
                    )

                content_length = response.headers.get("content-length")
                if content_length and content_length.isdigit() and int(content_length) > MAX_FETCH_BYTES:
                    raise FetchSecurityError("Remote document exceeds the 512 KB limit.")

                chunks: list[bytes] = []
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > MAX_FETCH_BYTES:
                        raise FetchSecurityError("Remote document exceeds the 512 KB limit.")
                    chunks.append(chunk)

                encoding = response.encoding or "utf-8"
                text = b"".join(chunks).decode(encoding, errors="replace")[:MAX_CONTENT_CHARS]
                return text, content_type
    except FetchSecurityError:
        raise
    except httpx.TimeoutException as exc:
        raise FetchSecurityError("Remote fetch timed out after 8 seconds.") from exc
    except httpx.HTTPError as exc:
        raise FetchSecurityError(f"Failed to fetch URL: {exc.__class__.__name__}.") from exc
