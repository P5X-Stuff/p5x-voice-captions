"""Read the CRI @UTF tables used by the gallery's embedded audio banks."""
import struct

_FORMATS = ("B", "b", "H", "h", "I", "i", "Q", "q", "f", "d", "I", "II")


def table(data):
    if len(data) < 32 or data[:4] != b"@UTF":
        raise ValueError("Expected a CRI @UTF table")
    length, row, strings, payload, _, columns, stride, count = struct.unpack_from(">5IHHI", data, 4)
    row = 8 + (row & 0xFFFF)
    strings += 8
    payload += 8
    end = length + 8
    if not (32 <= row <= row + count * stride <= strings <= payload <= end <= len(data)):
        raise ValueError("Invalid @UTF table offsets")
    if count > 1_000_000:
        raise ValueError("Unexpected @UTF row count")

    def string(offset):
        start = strings + offset
        return data[start:data.index(b"\0", start, payload)].decode("utf-8", "replace")

    def read(pos, kind, fmt):
        values = fmt.unpack_from(data, pos)
        if kind == 10:
            return string(values[0])
        if kind == 11:
            start = payload + values[0]
            stop = start + values[1]
            if stop > end:
                raise ValueError("Invalid @UTF blob length")
            return data[start:stop]
        return values[0]

    rows = [{} for _ in range(count)]
    pos, offset = 32, 0
    for _ in range(columns):
        flags, name = struct.unpack_from(">BI", data, pos)
        pos += 5
        if flags & 0x80:
            pos += 4
        key = string(name)
        kind = flags & 0x0F
        if kind >= len(_FORMATS):
            raise ValueError(f"Unknown @UTF type {kind}")
        fmt = struct.Struct(">" + _FORMATS[kind])
        default = b"" if kind == 11 else 0
        if flags & 0x20:
            default = read(pos, kind, fmt)
            pos += fmt.size
        if pos > row:
            raise ValueError("Invalid @UTF column descriptor")
        if flags & 0x40:
            if offset + fmt.size > stride:
                raise ValueError("Invalid @UTF row stride")
            for index, record in enumerate(rows):
                record[key] = read(row + index * stride + offset, kind, fmt)
            offset += fmt.size
        else:
            for record in rows:
                record[key] = default
    return rows
