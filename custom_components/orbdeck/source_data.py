"""Bounded configuration and extraction for shared API sources."""
import ipaddress
import math
import re
from urllib.parse import parse_qsl, urlsplit
from uuid import uuid4

MAX_SOURCES = 16
MAX_FIELDS = 16
MAX_BYTES = 256 * 1024
MIN_INTERVAL = 60
MAX_INTERVAL = 86400
MAX_PATHS = 100
_KEY = re.compile(r"[A-Za-z0-9_-]+")
_HEADER = re.compile(r"[A-Za-z0-9_-]+")
_BLOCKED_HEADERS = {"host", "connection", "transfer-encoding", "content-length",
                    "upgrade", "proxy-authorization", "proxy-connection",
                    "forwarded", "x-forwarded-for", "x-forwarded-host",
                    "x-forwarded-proto", "te", "trailer", "expect", "accept-encoding"}


def public_address(value):
    """Reject internal, reserved and IPv6 transition addresses."""
    try:
        addr = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            return public_address(str(addr.ipv4_mapped))
        if (addr.is_site_local or addr.sixtofour or addr.teredo or addr.scope_id
                or addr in ipaddress.ip_network("64:ff9b::/96")
                or addr in ipaddress.ip_network("64:ff9b:1::/48")):
            return False
    return addr.is_global and not (addr.is_multicast or addr.is_reserved or addr.is_unspecified)


def validate_url(value):
    if (not isinstance(value, str) or not 1 <= len(value) <= 2048
            or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value)
            or "\\" in value):
        raise ValueError("Enter a valid HTTP(S) URL.")
    try:
        parsed = urlsplit(value)
        port = parsed.port
        host = parsed.hostname
    except ValueError:
        raise ValueError("Enter a valid HTTP(S) URL.") from None
    if (parsed.scheme not in ("http", "https") or not host
            or parsed.username is not None or parsed.password is not None
            or parsed.fragment or "%" in parsed.netloc
            or port not in (None, 80 if parsed.scheme == "http" else 443)):
        raise ValueError("Use HTTP(S), standard ports, and no embedded credentials or fragments.")
    if any(key.lower().replace("-", "_") in {"key", "api_key", "apikey", "token", "access_token", "auth", "authorization", "password", "secret", "client_secret", "signature"}
           for key, _ in parse_qsl(parsed.query, keep_blank_values=True)):
        raise ValueError("Put API credentials in HTTPS headers, not the URL.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if "." not in host or host.rstrip(".").lower().endswith((".local", ".localhost", ".internal", ".home.arpa")):
            raise ValueError("Only public API destinations are supported.")
        # Reject ambiguous legacy numeric address forms accepted by some resolvers.
        if all(re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]+)", p, re.I) for p in host.rstrip(".").split(".")):
            raise ValueError("Use an unambiguous public hostname or IP.")
    else:
        if not public_address(host):
            raise ValueError("Only public API destinations are supported.")
    return value


def path_tokens(path):
    """Root is empty; object keys use dots, array indices use brackets."""
    if not isinstance(path, str) or len(path) > 160:
        raise ValueError("Invalid JSON field path.")
    if not path:
        return []
    tokens = []
    pos = 0
    while pos < len(path):
        if len(tokens) >= 8:
            raise ValueError("JSON paths may contain at most eight steps.")
        if path[pos] == "[":
            m = re.match(r"\[(0|[1-9][0-9]{0,3})\]", path[pos:])
            if not m:
                raise ValueError("Invalid JSON array index.")
            tokens.append(int(m[1]))
        else:
            if pos:
                if path[pos] != ".":
                    raise ValueError("Use dot-separated keys and [index] for arrays.")
                pos += 1
            m = _KEY.match(path, pos)
            if not m:
                raise ValueError("Invalid JSON object key.")
            tokens.append(m[0])
            pos = m.end()
            continue
        pos += m.end()
    return tokens


def extract(document, path):
    value = document
    for part in path_tokens(path):
        if isinstance(part, int):
            if not isinstance(value, list) or part >= len(value):
                raise ValueError("Field not found.")
        elif not isinstance(value, dict) or part not in value:
            raise ValueError("Field not found.")
        value = value[part]
    return value


def header_values(headers):
    """Do not publish configured secrets, including echoed bearer tokens."""
    values = set()
    for value in headers.values():
        # HTTP implementations may normalize surrounding whitespace.
        # Compare both the original and normalized header/token forms.
        values.update((value, value.strip()))
        parts = value.strip().split(None, 1)
        if len(parts) == 2:
            values.add(parts[1].strip())
    return values


def safe_value(value, field, plain, secrets):
    # Check the original text before stripping whitespace or converting it to
    # a number: either operation can change an echoed credential (e.g. 00123).
    if isinstance(value, str):
        if any(secret and secret in value for secret in secrets):
            return None
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            # JSON permits escaped unpaired surrogates in some decoders;
            # HA sensor states and WebSocket responses require valid UTF-8.
            return None
    if field["type"] == "number":
        if plain and isinstance(value, str):
            try:
                value = float(value.strip())
            except (ValueError, OverflowError):
                return None
        if type(value) not in (int, float):
            return None
        try:
            if not math.isfinite(value) or len(str(value)) > 255:
                return None
        except (OverflowError, ValueError):
            return None
    else:
        if not isinstance(value, str):
            return None
        value = value.strip()
        if not value:
            return None
    if any(secret and secret in str(value) for secret in secrets):
        return None
    if isinstance(value, str) and len(value) > 255:
        value = value[:254] + "…"
    return value


def field_values(document, source):
    secrets = header_values(source["headers"])
    result = {}
    for field in source["fields"]:
        try:
            value = extract(document, field["path"])
        except ValueError:
            value = None
        result[field["id"]] = safe_value(value, field, source["format"] == "text", secrets)
    return result


def discover_paths(document, secrets=()):
    """Bounded scalar path/type discovery; never expose raw response values."""
    result = []
    budget = 1000
    def walk(value, path, depth):
        nonlocal budget
        budget -= 1
        if budget < 0 or len(result) >= MAX_PATHS or depth > 8 or len(path) > 160:
            return
        if any(secret and secret in path for secret in secrets):
            return
        if isinstance(value, dict):
            for key, child in list(value.items())[:MAX_PATHS]:
                if _KEY.fullmatch(key):
                    walk(child, f"{path}.{key}" if path else key, depth+1)
        elif isinstance(value, list):
            for i, child in enumerate(value[:20]):
                walk(child, f"{path}[{i}]", depth+1)
        elif type(value) in (str, int, float):
            if isinstance(value, str) and any(secret and secret in value for secret in secrets):
                return
            result.append({"path": path, "type": "text" if isinstance(value, str) else "number"})
    walk(document, "", 0)
    return result


def normalize_source(data, previous=None):
    if not isinstance(data, dict):
        raise ValueError("Invalid source.")
    name = data.get("name")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60:
        raise ValueError("Enter a source name (1–60 characters).")
    url = validate_url(data.get("url"))
    fmt = data.get("format")
    interval = data.get("interval")
    if fmt not in ("json", "text"):
        raise ValueError("Choose JSON or plain text.")
    if type(interval) is not int or not MIN_INTERVAL <= interval <= MAX_INTERVAL:
        raise ValueError("Interval must be 60–86400 whole seconds.")
    mode = data.get("headers_mode", "keep")
    if mode not in ("keep", "replace", "clear"):
        raise ValueError("Invalid header operation.")
    headers = dict(previous["headers"]) if previous and mode == "keep" else {}
    if mode == "replace":
        raw = data.get("headers")
        if not isinstance(raw, dict) or len(raw) > 8:
            raise ValueError("Use at most eight HTTP headers.")
        for key, value in raw.items():
            if (not isinstance(key, str) or not _HEADER.fullmatch(key) or len(key) > 64
                    or key.lower() in _BLOCKED_HEADERS or key.lower() in {k.lower() for k in headers}
                    or not isinstance(value, str) or not 1 <= len(value) <= 1024
                    or any(ord(c) < 32 or ord(c) > 126 for c in value)):
                raise ValueError("Invalid or restricted HTTP header.")
            headers[key] = value
    needs_headers = bool(previous and previous.get("needs_headers") and mode == "keep")
    if (headers or needs_headers) and urlsplit(url).scheme != "https":
        raise ValueError("HTTP headers require HTTPS.")
    # Never carry credentials to a different origin by an innocent URL edit.
    if headers and mode == "keep" and previous:
        old, new = urlsplit(previous["url"]), urlsplit(url)
        if (old.scheme, old.hostname, old.port or 443) != (new.scheme, new.hostname, new.port or 443):
            raise ValueError("Changing the API origin requires replacing or clearing headers.")
    raw_fields = data.get("fields")
    if not isinstance(raw_fields, list) or not 1 <= len(raw_fields) <= MAX_FIELDS:
        raise ValueError("Configure 1–16 fields.")
    allowed_ids = {f["id"] for f in previous["fields"]} if previous else set()
    fields, seen, names = [], set(), set()
    for raw in raw_fields:
        if not isinstance(raw, dict):
            raise ValueError("Invalid field.")
        key = raw.get("id")
        if key is not None and (not isinstance(key, str) or key not in allowed_ids or key in seen):
            raise ValueError("Unknown or duplicate field ID.")
        key = key or uuid4().hex
        field_name = raw.get("name")
        kind = raw.get("type")
        path = raw.get("path", "")
        unit = raw.get("unit", "")
        if (not isinstance(field_name, str) or not 1 <= len(field_name.strip()) <= 60
                or field_name.strip().casefold() in names):
            raise ValueError("Use unique field names (1–60 characters).")
        if kind not in ("number", "text"):
            raise ValueError("Choose Number or Text for each field.")
        path_tokens(path)
        if fmt == "text" and path:
            raise ValueError("Plain-text responses require an empty path.")
        if not isinstance(unit, str) or len(unit) > 16 or (kind == "text" and unit):
            raise ValueError("Only numeric fields support units (max. 16 characters).")
        seen.add(key)
        names.add(field_name.strip().casefold())
        fields.append({"id": key, "name": field_name.strip(), "type": kind, "path": path, "unit": unit.strip()})
    return {"id": previous["id"] if previous else uuid4().hex,
            "name": name.strip(), "url": url, "format": fmt,
            "interval": interval, "headers": headers, "fields": fields,
            **({"needs_headers": True} if needs_headers else {})}


def public_source(source):
    return {**{k: v for k, v in source.items() if k != "headers"},
            "has_headers": bool(source["headers"]) or source.get("needs_headers", False)}
