"""Strict anti-SSRF HTTPS public URL fetcher with DNS-pinning against rebinding."""

from __future__ import annotations

import ipaddress
import socket
import typing
from urllib.parse import urlparse

import httpcore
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


def _resolve_and_validate_ips(hostname: str, port: int) -> list[str]:
    """Resolve DNS once and ensure every returned IP address is publicly routable."""
    # Reject literal private/loopback IP addresses immediately before DNS.
    try:
        ipaddress.ip_address(hostname)
        if not _is_ip_allowed(hostname):
            raise FetchSecurityError(f"IP address '{hostname}' is not a public routable address.")
        return [hostname]
    except ValueError:
        pass

    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise FetchSecurityError(f"Could not resolve hostname '{hostname}'.") from exc

    resolved_ips = sorted({info[4][0] for info in addr_infos if info and info[4]})
    if not resolved_ips:
        raise FetchSecurityError(f"Hostname '{hostname}' did not resolve to any IP address.")

    for ip_str in resolved_ips:
        if not _is_ip_allowed(ip_str):
            raise FetchSecurityError(f"Resolved IP '{ip_str}' for '{hostname}' is blocked by anti-SSRF policy.")

    return resolved_ips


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

    port = parsed.port or 443
    _resolve_and_validate_ips(hostname, port)
    return cleaned


class _PinnedPublicNetworkBackend(httpcore.SyncBackend):
    """Connects only to an already-validated public IP to prevent DNS rebinding (TOCTOU)."""

    def __init__(self, expected_host: str, pinned_ip: str) -> None:
        super().__init__()
        self._expected_host = expected_host.lower()
        self._pinned_ip = pinned_ip

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: typing.Iterable[typing.Any] | None = None,
    ) -> httpcore.NetworkStream:
        target_ip = self._pinned_ip if host.lower() == self._expected_host else _resolve_and_validate_ips(host, port)[0]
        if not _is_ip_allowed(target_ip):
            raise FetchSecurityError(f"Peer IP '{target_ip}' is blocked by anti-SSRF policy.")
        return super().connect_tcp(
            target_ip,
            port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )


def fetch_public_page(url: str) -> tuple[str, str]:
    """Fetch a public HTTPS page safely with DNS pinning, no redirects, and a 512 KB cap."""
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

    port = parsed.port or 443
    validated_ips = _resolve_and_validate_ips(hostname, port)
    pinned_ip = validated_ips[0]

    # Build an httpx transport whose underlying connection pool pins TCP connections to `pinned_ip`
    # while preserving original URL, Host header, TLS SNI, and certificate hostname validation.
    pool = httpcore.ConnectionPool(
        network_backend=_PinnedPublicNetworkBackend(hostname, pinned_ip),
        max_connections=1,
        max_keepalive_connections=0,
    )

    try:
        with httpx.Client(
            transport=_PoolTransport(pool),
            follow_redirects=False,
            timeout=FETCH_TIMEOUT_SECONDS,
            headers={
                "User-Agent": "citabilitygraph/0.1 (+https://github.com/alexandrmotologa/citabilitygraph)",
                "Accept": "text/html,text/markdown,text/plain;q=0.9",
            },
        ) as client:
            with client.stream("GET", cleaned) as response:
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
    finally:
        pool.close()


class _PoolTransport(httpx.BaseTransport):
    """Minimal httpx BaseTransport delegating to a DNS-pinned httpcore.ConnectionPool."""

    def __init__(self, pool: httpcore.ConnectionPool) -> None:
        self._pool = pool

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        core_req = httpcore.Request(
            method=request.method,
            url=httpcore.URL(
                scheme=request.url.raw_scheme,
                host=request.url.raw_host,
                port=request.url.port,
                target=request.url.raw_path,
            ),
            headers=request.headers.raw,
            content=request.stream,
            extensions=request.extensions,
        )
        core_resp = self._pool.handle_request(core_req)
        return httpx.Response(
            status_code=core_resp.status,
            headers=core_resp.headers,
            stream=_CoreByteStream(core_resp.stream, core_resp.close),
            extensions=core_resp.extensions,
        )


class _CoreByteStream(httpx.SyncByteStream):
    def __init__(self, stream: typing.Iterable[bytes], close_fn: typing.Callable[[], None]) -> None:
        self._stream = stream
        self._close_fn = close_fn

    def __iter__(self) -> typing.Iterator[bytes]:
        yield from self._stream

    def close(self) -> None:
        self._close_fn()
