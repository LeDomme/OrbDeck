"""Dependency-free raw LZ4 block encoder for short indexed artwork tiles."""


def compress_raw(data: bytes) -> bytes:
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
        if len(positions) > 8:
            positions.pop(0)

    while i <= size - 12:
        best, offset = 0, 0
        for pos in reversed(seen.get(data[i:i + 4], ())):
            if i - pos > 65535:
                continue
            length = 4
            while i + length < size - 5 and data[pos + length] == data[i + length]:
                length += 1
            if length > best:
                best, offset = length, i - pos
        if best < 4:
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
