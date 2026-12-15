"""Regression tests for the CI OTA image size gate."""
import unittest

from tools.check_firmware_size import EXPECTED_SLOT_BYTES, PARTITION, check_image


def entry(subtype, size=EXPECTED_SLOT_BYTES, kind=0):
    return PARTITION.pack(0x50AA, kind, subtype, 0, size, b"app", 0)


def table(*entries):
    return b"".join(entries) + b"\xff" * PARTITION.size


class FirmwareSizeTest(unittest.TestCase):
    def test_exact_fit_and_headroom(self):
        slots = table(entry(0x10), entry(0x11))
        self.assertEqual(check_image(b"\xe9", slots), (1, EXPECTED_SLOT_BYTES))
        image = b"\xe9" + bytes(EXPECTED_SLOT_BYTES - 1)
        self.assertEqual(check_image(image, slots), (EXPECTED_SLOT_BYTES, EXPECTED_SLOT_BYTES))

    def test_reject_oversized_image(self):
        with self.assertRaisesRegex(ValueError, "exceeds slot"):
            check_image(b"\xe9" + bytes(EXPECTED_SLOT_BYTES), table(entry(0x10), entry(0x11)))

    def test_reject_missing_duplicate_or_changed_slots(self):
        for slots in (table(entry(0x10)), table(entry(0x10), entry(0x10)),
                      table(entry(0x10), entry(0x11, EXPECTED_SLOT_BYTES - 1)),
                      table(entry(0x10), entry(0x11, kind=1))):
            with self.subTest(slots=slots), self.assertRaises(ValueError):
                check_image(b"\xe9", slots)

    def test_reject_invalid_image_and_table(self):
        slots = table(entry(0x10), entry(0x11))
        for image in (b"", b"invalid"):
            with self.assertRaises(ValueError):
                check_image(image, slots)
        for invalid in (b"", b"invalid", bytes(PARTITION.size)):
            with self.assertRaises(ValueError):
                check_image(b"\xe9", invalid)
