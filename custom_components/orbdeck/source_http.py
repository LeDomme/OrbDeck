"""HTTP transport restricted to public destinations, without redirects or proxies."""
import asyncio
import json
import socket

import aiohttp
from aiohttp.abc import AbstractResolver
from yarl import URL

from .source_data import MAX_BYTES, public_address, validate_url


class PublicResolver(AbstractResolver):
    async def resolve(self, host, port=0, family=socket.AF_INET):
        # Validate the actual addresses that the connector will use, not a
        # preliminary DNS lookup followed by a second, rebindable resolution.
        records = await asyncio.get_running_loop().getaddrinfo(
            host, port, family=family, type=socket.SOCK_STREAM)
        if not records or any(not public_address(record[4][0]) for record in records):
            raise OSError("Non-public destination")
        return [{"hostname": host, "host": record[4][0], "port": record[4][1],
                 "family": record[0], "proto": record[2], "flags": socket.AI_NUMERICHOST}
                for record in records]

    async def close(self):
        pass


def reject_constant(_value):
    raise ValueError("Non-finite JSON constant")


async def fetch_document(source):
    """One bounded GET. Never include a URL, credentials or body in errors."""
    try:
        url = URL(validate_url(source["url"]))
        # Revalidate yarl's canonical host, including alternative numeric forms.
        validate_url(str(url))
        connector = aiohttp.TCPConnector(resolver=PublicResolver(), use_dns_cache=False,
                                         force_close=True, limit=1)
        timeout = aiohttp.ClientTimeout(total=10, connect=5, sock_read=5)
        async with aiohttp.ClientSession(connector=connector, timeout=timeout,
                                         trust_env=False, cookie_jar=aiohttp.DummyCookieJar(),
                                         auto_decompress=False) as session:
            headers = {"Accept": "application/json, text/plain", "Accept-Encoding": "identity",
                       **source["headers"]}
            async with session.get(url, headers=headers, allow_redirects=False) as response:
                if not 200 <= response.status < 300:
                    return None, f"HTTP {response.status}"
                if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                    return None, "Compressed responses are not supported"
                if response.content_length is not None and response.content_length > MAX_BYTES:
                    return None, "Response exceeds 256 KiB"
                body = bytearray()
                async for chunk in response.content.iter_chunked(8192):
                    if len(body) + len(chunk) > MAX_BYTES:
                        return None, "Response exceeds 256 KiB"
                    body.extend(chunk)
                document = body.decode("utf-8-sig")
                if source["format"] == "json":
                    document = json.loads(document, parse_constant=reject_constant)
                return document, None
    except asyncio.TimeoutError:
        return None, "Request timed out"
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError):
        return None, "Invalid response or URL"
    except (aiohttp.ClientError, OSError):
        return None, "Connection failed or destination blocked"
