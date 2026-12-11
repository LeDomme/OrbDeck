"""Dependency-free raw LZ4 block encoder for short indexed artwork tiles."""


def _compress(data: bytes, depth: int, lazy: bool) -> bytes:
    """Produce a standard LZ4 block with the last five bytes as literals."""
    size = len(data)
    out = bytearray()
    seen = {}
    anchor = i = 0

    def emit_length(length):
        while length >= 255:
            out.append(255)
            length -= 255
        out.append(length)

    def remember(pos):
        key = data[pos:pos + 4]
        positions = seen.setdefault(key, [])
        positions.append(pos)
        if len(positions) > depth:
            positions.pop(0)

    def find_match(start):
        best, offset = 0, 0
        limit = size - 5 - start
        for pos in reversed(seen.get(data[start:start + 4], ())):
            if start - pos > 65535:
                continue
            # Skip candidates unable to improve the current match.
            if best >= 4 and data[pos + best - 1] != data[start + best - 1]:
                continue
            length = 4
            while length < limit and data[pos + length] == data[start + length]:
                length += 1
            if length > best:
                best, offset = length, start - pos
                if best == limit:
                    break
        return best, offset

    while i <= size - 12:
        best, offset = find_match(i)
        if best < 4:
            remember(i)
            i += 1
            continue
        if lazy and i < size - 12 and best < size - 5 - i:
            # A literal followed by a substantially longer match can be smaller.
            following, _ = find_match(i + 1)
            if following > best + 1:
                remember(i)
                i += 1
                continue
        literals = i - anchor
        match = best - 4
        out.append((min(literals, 15) << 4) | min(match, 15))
        if literals >= 15:
            emit_length(literals - 15)
        out.extend(data[anchor:i])
        out.extend((offset & 255, offset >> 8))
        if match >= 15:
            emit_length(match - 15)
        end = i + best
        while i < end:
            remember(i)
            i += 1
        anchor = i
    literals = size - anchor
    out.append(min(literals, 15) << 4)
    if literals >= 15:
        emit_length(literals - 15)
    out.extend(data[anchor:])
    return bytes(out)


def compress_baseline(data: bytes) -> bytes:
    """The v0.4.0 eight-candidate greedy encoder (same output)."""
    return _compress(data, depth=8, lazy=False)


def compress_raw(data: bytes) -> bytes:
    """Pick the smaller lossless LZ4 block without changing the decoder."""
    baseline = compress_baseline(data)
    candidate = _compress(data, depth=32, lazy=True)
    return candidate if len(candidate) < len(baseline) else baseline
