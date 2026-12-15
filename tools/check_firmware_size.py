"""Check the actual OTA image against both generated ESP32 OTA app slots."""

import argparse
from pathlib import Path
import struct

EXPECTED_SLOT_BYTES = 1835008
PARTITION = struct.Struct("<HBBII16sI")


def ota_slots(table: bytes) -> dict[int, int]:
    """Read the binary ESP-IDF partition entries, not compiler estimates."""
    if len(table) < PARTITION.size or len(table) % PARTITION.size:
        raise ValueError("Invalid partition table length")
    slots = {}
    for offset in range(0, len(table), PARTITION.size):
        entry = table[offset:offset + PARTITION.size]
        magic, kind, subtype, _, size, _, _ = PARTITION.unpack(entry)
        if magic in (0xFFFF, 0xEBEB):  # End marker or ESP-IDF MD5 record.
            break
        if magic != 0x50AA:
            raise ValueError("Invalid partition entry magic")
        if kind == 0 and 0x10 <= subtype <= 0x1F:
            if subtype in slots:
                raise ValueError("Duplicate OTA application slot")
            slots[subtype] = size
    if slots != {0x10: EXPECTED_SLOT_BYTES, 0x11: EXPECTED_SLOT_BYTES}:
        raise ValueError(f"Unexpected OTA slot layout: {slots}")
    return slots


def check_image(image: bytes, table: bytes) -> tuple[int, int]:
    if not image or image[0] != 0xE9:
        raise ValueError("Missing or invalid ESP32 application image")
    limit = min(ota_slots(table).values())
    if len(image) > limit:
        raise ValueError(f"OTA image exceeds slot by {len(image) - limit} bytes")
    return len(image), limit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("partition_table", type=Path)
    args = parser.parse_args()
    try:
        used, limit = check_image(args.image.read_bytes(), args.partition_table.read_bytes())
    except (OSError, ValueError) as error:
        parser.exit(1, f"OTA partition check failed: {error}\n")
    print("### Actual OTA image size")
    print()
    print("| Image | OTA slot (each) | Remaining | Used |")
    print("| ---: | ---: | ---: | ---: |")
    print(f"| {used:,} B | {limit:,} B | {limit-used:,} B | {used/limit:.2%} |")


if __name__ == "__main__":
    main()
