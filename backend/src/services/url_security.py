"""Network boundary helpers for server-side URL fetches."""
import ipaddress
import socket
from urllib.parse import urlparse


SAFE_URL_ERRORS = frozenset({
    'url must use https',
    'url must include a hostname',
    'url must not include credentials',
    'url hostname could not be resolved',
    'url hostname resolves to a non-public address',
})


def validate_public_https_url(raw_url: str, *, label: str = 'url') -> None:
    """Reject URLs that could target internal networks or local services."""
    parsed = urlparse(raw_url or '')
    if parsed.scheme != 'https':
        raise ValueError(f'{label} must use https')
    if not parsed.hostname:
        raise ValueError(f'{label} must include a hostname')
    if parsed.username or parsed.password:
        raise ValueError(f'{label} must not include credentials')

    try:
        addr_infos = socket.getaddrinfo(
            parsed.hostname,
            parsed.port or 443,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        raise ValueError(f'{label} hostname could not be resolved') from exc

    for info in addr_infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError(f'{label} hostname resolves to a non-public address')
