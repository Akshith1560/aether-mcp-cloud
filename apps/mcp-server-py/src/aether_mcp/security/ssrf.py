import socket
from ipaddress import ip_address
from urllib.parse import urlsplit


def public_addresses(url: str) -> frozenset[str]:
    """Transport must pin a returned IP and repeat validation on redirects."""
    parts = urlsplit(url)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username is not None
        or "\\" in url
        or "%" in parts.netloc
    ):
        raise ValueError("Invalid destination")
    records = socket.getaddrinfo(parts.hostname, parts.port, type=socket.SOCK_STREAM)
    addresses = frozenset(str(record[4][0]) for record in records)
    if not addresses:
        raise ValueError("Unresolved destination")
    for value in addresses:
        ip = ip_address(value)
        if not ip.is_global or ip.is_multicast or ip.is_reserved:
            raise ValueError("Restricted address")
    return addresses
