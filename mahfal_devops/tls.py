"""TLS certificate inspection for HTTPS services."""

import socket
import ssl
from datetime import datetime, timezone


def _format_name(parts: tuple) -> str:
    values = []
    for group in parts:
        for key, value in group:
            values.append(f"{key}={value}")
    return ", ".join(values) or "unavailable"


def tls_check(hostname: str, port: int = 443, timeout: float = 5.0, warning_days: int = 30) -> dict[str, object]:
    """Inspect a server's trusted TLS certificate without sending application data."""
    host = hostname.strip()
    if not host or "://" in host or "/" in host:
        raise ValueError("Provide a hostname only, without a scheme or path")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError("Port must be an integer between 1 and 65535")
    if timeout <= 0:
        raise ValueError("Timeout must be greater than zero")
    if not isinstance(warning_days, int) or isinstance(warning_days, bool) or warning_days < 0:
        raise ValueError("Warning days must be a non-negative integer")

    context = ssl.create_default_context()
    try:
        with socket.create_connection((host, port), timeout=timeout) as raw_socket:
            with context.wrap_socket(raw_socket, server_hostname=host) as tls_socket:
                certificate = tls_socket.getpeercert()
                tls_version = tls_socket.version() or "unknown"
    except (OSError, ssl.SSLError) as exc:
        raise ValueError(f"TLS connection or certificate verification failed: {exc}") from exc

    not_after = certificate.get("notAfter")
    if not not_after:
        raise ValueError("The server did not provide a readable certificate expiry date")
    try:
        expiry = datetime.fromtimestamp(ssl.cert_time_to_seconds(not_after), tz=timezone.utc)
    except (ValueError, OverflowError, OSError) as exc:
        raise ValueError(f"Could not parse certificate expiry date: {exc}") from exc

    now = datetime.now(timezone.utc)
    days_remaining = int((expiry - now).total_seconds() // 86400)
    return {
        "hostname": host,
        "port": port,
        "TLS version": tls_version,
        "subject": _format_name(certificate.get("subject", ())),
        "issuer": _format_name(certificate.get("issuer", ())),
        "expires_at_utc": expiry.isoformat(),
        "days_remaining": days_remaining,
        "healthy": days_remaining >= warning_days,
        "warning_days": warning_days,
    }
