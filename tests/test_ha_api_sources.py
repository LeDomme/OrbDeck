"""Dependency-free API configuration, extraction and shared polling tests."""
import asyncio
from copy import deepcopy
import importlib
from pathlib import Path
import socket
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/orbdeck"
PACKAGE = "orbdeck_source_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(ROOT)]
sys.modules[PACKAGE] = pkg
data = importlib.import_module(PACKAGE + ".source_data")


def example(**changes):
    return {"name": "Example", "url": "https://api.example.com/data",
            "format": "json", "interval": 300,
            "fields": [{"name": "Count", "type": "number", "path": "items[0].count", "unit": ""},
                       {"name": "Message", "type": "text", "path": "message", "unit": ""}], **changes}


class SourceDataTest(unittest.TestCase):
    def test_extract_and_discovery(self):
        source = data.normalize_source(example())
        result = data.field_values({"items": [{"count": 42}], "message": "Hello"}, source)
        self.assertEqual(list(result.values()), [42, "Hello"])
        self.assertEqual(data.extract([{"name": "A"}], "[0].name"), "A")
        self.assertEqual(data.extract(5, ""), 5)
        self.assertIn({"path": "items[0].count", "type": "number"},
                      data.discover_paths({"items": [{"count": 42}]}))
        for path in ("a..b", "a[-1]", "a[01]", "a[0]b", "a[10000]", "a.b.c.d.e.f.g.h.i"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                data.path_tokens(path)

    def test_numbers_text_and_missing(self):
        source = data.normalize_source(example())
        for value in (True, "42", float("inf"), None, [], {}, 10**400):
            self.assertEqual(list(data.field_values({"items": [{"count": value}]}, source).values()), [None, None])
        self.assertEqual(list(data.field_values({"items": [{"count": 0}], "message": " "}, source).values()), [0, None])
        self.assertEqual(list(data.field_values({"message": "a"*300}, source).values())[1], "a"*254+"…")
        plain = data.normalize_source(example(format="text", fields=[
            {"name": "Number", "type": "number", "path": "", "unit": "W"},
            {"name": "Text", "type": "text", "path": "", "unit": ""}]))
        self.assertEqual(list(data.field_values(" 12.5\n", plain).values()), [12.5, "12.5"])
        self.assertEqual(list(data.field_values("nan", plain).values()), [None, "nan"])

    def test_echoed_credentials_before_numeric_or_text_normalization(self):
        for secret, raw in (("00123", " 00123\n"), ("1e3", "1e3"), (" 123 ", " 123 ")):
            with self.subTest(secret=secret):
                source = data.normalize_source(example(format="text", headers_mode="replace",
                    headers={"X-API-Key": secret}, fields=[
                        {"name": "Number", "type": "number", "path": "", "unit": ""},
                        {"name": "Text", "type": "text", "path": "", "unit": ""}]))
                self.assertEqual(list(data.field_values(raw, source).values()), [None, None])
                self.assertEqual(list(data.field_values("42", source).values()), [42, "42"])

    def test_normalized_header_echoes_and_invalid_unicode(self):
        for header, echoed in ((" 123 ", "123"), ("Bearer fixture-value ", "fixture-value"),
                               ("Bearer    fixture-value", "fixture-value")):
            with self.subTest(header=header):
                source = data.normalize_source(example(headers_mode="replace",
                    headers={"Authorization": header}))
                result = data.field_values({"message": echoed}, source)
                self.assertIsNone(list(result.values())[1])
                self.assertEqual(data.discover_paths({"message": echoed},
                                 data.header_values(source["headers"])), [])
        source = data.normalize_source(example())
        invalid = chr(0xd800)
        self.assertIsNone(list(data.field_values({"message": invalid}, source).values())[1])
        self.assertEqual(list(data.field_values({"message": "Grüße ☀"}, source).values())[1], "Grüße ☀")

    def test_public_destinations(self):
        for addr in ("127.0.0.1", "10.1.2.3", "172.16.0.1", "192.168.1.1",
                     "169.254.169.254", "100.64.1.1", "0.0.0.0", "224.1.1.1",
                     "::1", "fe80::1", "fd00::1", "fec0::1", "feff::1", "::ffff:127.0.0.1", "64:ff9b::a00:1",
                     "2002:7f00:1::1"):
            with self.subTest(addr=addr):
                self.assertFalse(data.public_address(addr))
        self.assertTrue(data.public_address("8.8.8.8"))
        self.assertTrue(data.public_address("2606:4700:4700::1111"))
        for url in ("file:///etc/passwd", "ftp://example.com/a", "http://localhost/",
                    "https://192.168.1.1/", "http://127.1/", "http://2130706433/",
                    "http://0177.0.0.1/", "http://0x7f.0.0.1/", "http://[::1]/",
                    "https://example.com:8443/", "https://user:pass@example.com/",
                    "http://[fec0::1]/",
                    "https://example.com/#fragment", "https://example.com/?api_key=secret",
                    "https://example.local/", "https://example.com\\@evil.com/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                data.validate_url(url)
        self.assertEqual(data.validate_url("https://example.com/?q=test"), "https://example.com/?q=test")

    def test_headers_are_write_only_and_origin_bound(self):
        source = data.normalize_source(example(headers_mode="replace",
            headers={"Authorization": "Bearer SENSITIVE123"}))
        self.assertNotIn("headers", data.public_source(source))
        self.assertTrue(data.public_source(source)["has_headers"])
        self.assertNotIn("SENSITIVE123", str(data.public_source(source)))
        self.assertEqual(list(data.field_values({"message": "SENSITIVE123"}, source).values()), [None, None])
        self.assertEqual(data.discover_paths({"token": "SENSITIVE123"},
                         data.header_values(source["headers"])), [])
        edited = {**source, "name": "Renamed", "headers_mode": "keep"}
        same = data.normalize_source(edited, source)
        self.assertEqual(same["id"], source["id"])
        self.assertEqual(same["fields"], source["fields"])
        self.assertEqual(same["headers"], source["headers"])
        with self.assertRaises(ValueError):
            data.normalize_source({**edited, "url": "https://other.example.com/"}, source)
        cleared = data.normalize_source({**edited, "url": "https://other.example.com/",
                                         "headers_mode": "clear"}, source)
        self.assertEqual(cleared["headers"], {})
        for headers in ({"Host": "127.0.0.1"}, {"X-Key": "abc\r\nHost: x"}, {"X-Key": "a", "x-key": "b"}):
            with self.assertRaises(ValueError):
                data.normalize_source(example(headers_mode="replace", headers=headers))
        with self.assertRaises(ValueError):
            data.normalize_source(example(url="http://example.com", headers_mode="replace",
                                          headers={"Authorization": "Bearer x"}))

    def test_bounded_validation(self):
        for value in (0, 59, 86401, 60.5, True, "60"):
            with self.assertRaises(ValueError):
                data.normalize_source(example(interval=value))
        for fields in ([], [example()["fields"][0]]*17,
                       [{"name": "Text", "type": "text", "path": "", "unit": "W"}],
                       [{"id": "foreign", "name": "Text", "type": "text", "path": "", "unit": ""}]):
            with self.assertRaises(ValueError):
                data.normalize_source(example(fields=fields))
        self.assertLessEqual(len(data.discover_paths({str(i): i for i in range(500)})), 100)


class RegistryTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.persisted = None
        class Store:
            def __init__(_self, *args, **kwargs):
                pass
            async def async_save(_self, value):
                self.persisted = deepcopy(value)
            async def async_load(_self):
                return deepcopy(self.persisted)
        self.entity_registry = types.SimpleNamespace(async_get_entity_id=Mock(return_value=None), async_remove=Mock())
        fake_registry = types.SimpleNamespace(async_get=lambda hass: self.entity_registry)
        fake_http = types.ModuleType(PACKAGE+".source_http")
        fake_http.fetch_document = AsyncMock(return_value=({"items": [{"count": 42}], "message": "Hello"}, None))
        modules = {
            "homeassistant": types.ModuleType("homeassistant"),
            "homeassistant.const": types.SimpleNamespace(EVENT_HOMEASSISTANT_STOP="stop"),
            "homeassistant.exceptions": types.SimpleNamespace(HomeAssistantError=type("HomeAssistantError", (Exception,), {})),
            "homeassistant.helpers": types.SimpleNamespace(entity_registry=fake_registry),
            "homeassistant.helpers.entity_registry": fake_registry,
            "homeassistant.helpers.storage": types.SimpleNamespace(Store=Store),
            "homeassistant.helpers.event": types.SimpleNamespace(async_track_time_interval=lambda *args: lambda: None),
            PACKAGE+".source_http": fake_http,
        }
        self.modules = patch.dict(sys.modules, modules)
        self.modules.start()
        self.addCleanup(self.modules.stop)
        self.mod = importlib.import_module(PACKAGE+".source_registry")
        self.addCleanup(sys.modules.pop, PACKAGE+".source_registry", None)
        self.hass = types.SimpleNamespace(bus=types.SimpleNamespace(async_listen_once=Mock()))
        class Catalog:
            def __init__(_self):
                _self.data = {}
                _self.lock = asyncio.Lock()
            async def _persist(_self, value):
                self.persisted = deepcopy(value)
                _self.data = value
        self.catalog = Catalog()
        self.manager = self.mod.SourceRegistry(self.hass, self.catalog)
        self.http = fake_http.fetch_document

    async def test_one_fetch_many_fields_and_failure(self):
        m = self.manager
        await m.initialize()
        result = await m.save(None, example(), m.revision)
        key = result["sources"][0]["id"]
        self.assertEqual(len(result["sources"][0]["fields"]), 2)
        await m.tick()
        self.http.assert_awaited_once()
        self.assertEqual(list(m.values.values()), [42, "Hello"])
        await m.tick()
        self.assertEqual(self.http.await_count, 1)
        self.http.return_value = (None, "HTTP 500")
        m.due[key] = 0
        await m.tick()
        self.assertEqual(list(m.values.values()), [None, None])
        self.assertEqual(m.status[key], "HTTP 500")
        self.http.return_value = ({"items": [{"count": 1}]}, None)
        m.due[key] = 0
        await m.tick()
        self.assertEqual(list(m.values.values()), [1, None])
        self.assertEqual(m.status[key], "Some fields unavailable")

    async def test_persistence_revision_edit_and_delete(self):
        m = self.manager
        initial = m.revision
        snapshot = await m.save(None, example(headers_mode="replace", headers={"X-API-Key": "secret-value"}), initial)
        source = snapshot["sources"][0]
        self.assertNotIn("secret-value", str(snapshot))
        with self.assertRaises(ValueError):
            await m.save(None, example(), initial)
        restarted = self.mod.SourceRegistry(self.hass, self.catalog)
        await restarted.initialize()
        self.assertEqual(restarted.sources, m.sources)
        edited = {**source, "name": "Renamed", "headers_mode": "keep"}
        result = await m.save(source["id"], edited, m.revision)
        self.assertEqual(result["sources"][0]["fields"][0]["id"], source["fields"][0]["id"])
        await m.delete(source["id"], m.revision)
        self.assertEqual(m.sources, {})
        self.assertEqual(self.persisted, {"api_sources": {}, "api_entity_ids": {}})

    async def test_poll_cannot_publish_deleted_source(self):
        m = self.manager
        result = await m.save(None, example(), m.revision)
        key = result["sources"][0]["id"]
        started, resume = asyncio.Event(), asyncio.Event()
        async def slow(_source):
            started.set()
            await resume.wait()
            return {"message": "old"}, None
        self.http.side_effect = slow
        task = asyncio.create_task(m.tick())
        await started.wait()
        await m.delete(key, m.revision)
        resume.set()
        await task
        self.assertEqual(m.values, {})
        self.assertEqual(m.status, {})

    async def test_test_response_and_throttle(self):
        m = self.manager
        result = await m.test(None, example())
        self.assertEqual(result["status"], "OK")
        self.assertEqual([x["value"] for x in result["values"]], [42, "Hello"])
        self.assertIn({"path": "items[0].count", "type": "number"}, result["paths"])
        with self.assertRaises(ValueError):
            await m.test(None, example())


class ResolverTest(unittest.IsolatedAsyncioTestCase):
    async def test_actual_dns_answers_checked(self):
        # The host regression suite has no HA or aiohttp dependency.
        aio = types.ModuleType("aiohttp")
        abc = types.SimpleNamespace(AbstractResolver=object)
        fake_yarl = types.SimpleNamespace(URL=lambda value: value)
        with patch.dict(sys.modules, {"aiohttp": aio, "aiohttp.abc": abc, "yarl": fake_yarl}):
            http = importlib.import_module(PACKAGE+".source_http")
            try:
                resolve = http.PublicResolver()
                answer = (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("8.8.8.8", 443))
                private = (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("127.0.0.1", 443))
                loop = asyncio.get_running_loop()
                with patch.object(loop, "getaddrinfo", AsyncMock(return_value=[answer])):
                    result = await resolve.resolve("example.com", 443)
                    self.assertEqual(result[0]["host"], "8.8.8.8")
                    self.assertEqual(result[0]["flags"], socket.AI_NUMERICHOST)
                site_local = (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, "",
                              ("fec0::1", 443, 0, 0))
                for blocked in (private, site_local):
                    with patch.object(loop, "getaddrinfo", AsyncMock(return_value=[answer, blocked])):
                        with self.assertRaises(OSError):
                            await resolve.resolve("example.com", 443)
            finally:
                sys.modules.pop(PACKAGE+".source_http", None)


class TransportTest(unittest.IsolatedAsyncioTestCase):
    """Exercise HTTP limits with a transport double; never contact a host."""

    async def test_one_bounded_request_and_sanitized_errors(self):
        class Context:
            def __init__(self, value):
                self.value = value

            async def __aenter__(self):
                return self.value

            async def __aexit__(self, *_args):
                pass

        async def chunks(values):
            for value in values:
                yield value

        for status, headers, length, body, expected in (
            (200, {}, None, [b'{"message":"ok"}'], ({"message": "ok"}, None)),
            (302, {"Location": "https://other.example.com/"}, None, [], (None, "HTTP 302")),
            (200, {"Content-Encoding": "gzip"}, None, [], (None, "Compressed responses are not supported")),
            (200, {}, data.MAX_BYTES + 1, [], (None, "Response exceeds 256 KiB")),
            (200, {}, None, [b"a" * data.MAX_BYTES, b"b"], (None, "Response exceeds 256 KiB")),
            (200, {}, None, [b"\xff"], (None, "Invalid response or URL")),
            (200, {}, None, [b'{"value":NaN}'], (None, "Invalid response or URL")),
        ):
            with self.subTest(status=status, headers=headers, length=length):
                response = types.SimpleNamespace(status=status, headers=headers, content_length=length,
                    content=types.SimpleNamespace(iter_chunked=lambda _: chunks(body)))
                session = types.SimpleNamespace(get=Mock(return_value=Context(response)))
                aio = types.ModuleType("aiohttp")
                aio.TCPConnector = Mock()
                aio.ClientTimeout = Mock()
                aio.ClientSession = Mock(return_value=Context(session))
                aio.DummyCookieJar = Mock()
                aio.ClientError = type("ClientError", (Exception,), {})
                with patch.dict(sys.modules, {"aiohttp": aio, "aiohttp.abc": types.SimpleNamespace(AbstractResolver=object),
                                              "yarl": types.SimpleNamespace(URL=lambda value: value)}):
                    http = importlib.import_module(PACKAGE + ".source_http")
                    try:
                        source = data.normalize_source(example())
                        self.assertEqual(await http.fetch_document(source), expected)
                        session.get.assert_called_once()
                        self.assertFalse(session.get.call_args.kwargs["allow_redirects"])
                        self.assertFalse(aio.ClientSession.call_args.kwargs["trust_env"])
                        self.assertFalse(aio.ClientSession.call_args.kwargs["auto_decompress"])
                        self.assertFalse(aio.TCPConnector.call_args.kwargs["use_dns_cache"])
                        aio.ClientTimeout.assert_called_once_with(total=10, connect=5, sock_read=5)
                        session.get.side_effect = aio.ClientError("private response fixture")
                        self.assertEqual(await http.fetch_document(source),
                                         (None, "Connection failed or destination blocked"))
                        session.get.side_effect = asyncio.TimeoutError()
                        self.assertEqual(await http.fetch_document(source), (None, "Request timed out"))
                    finally:
                        sys.modules.pop(PACKAGE + ".source_http", None)
