"""Pure Python raw LZ4 encoder tests, no third-party dependency."""
import importlib.util
from pathlib import Path
import random
import unittest

path = Path(__file__).resolve().parents[1] / "firmware" / "orbdeck_components" / "orbdeck_nixie_assets" / "codec.py"
spec = importlib.util.spec_from_file_location("orbdeck_codec", path)
codec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codec)


def decode(block):
    out = bytearray()
    i = 0

    def length(n):
        nonlocal i
        if n == 15:
            while True:
                v = block[i]
                i += 1
                n += v
                if v != 255:
                    break
        return n

    while i < len(block):
        token = block[i]
        i += 1
        literals = length(token >> 4)
        out.extend(block[i:i + literals])
        i += literals
        if i == len(block):
            break
        offset = int.from_bytes(block[i:i + 2], "little")
        i += 2
        if not 0 < offset <= len(out):
            raise ValueError("invalid match")
        count = length(token & 15) + 4
        for _ in range(count):
            out.append(out[-offset])
    return bytes(out)


class CodecTest(unittest.TestCase):
    def test_roundtrip(self):
        for raw in [b"", b"x", b"a" * 1440, bytes(range(256)) * 5,
                    b"abc" * 480] + [random.Random(i).randbytes(i) for i in range(1, 1500, 7)]:
            self.assertEqual(decode(codec.compress_raw(raw)), raw)

    def test_repetitive_tile(self):
        self.assertLess(len(codec.compress_raw(b"x" * 1440)), 30)
