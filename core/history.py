"""Bounded, local transcript retention. No additional persistent storage."""

VISIBLE_INDICES = 24_000
VISIBLE_LINES = 600
SAVED_CHARS = 12_000


def retention_excess(indices, lines):
    """Count what must leave the visible widget, including embedded items."""
    return max(0, indices - VISIBLE_INDICES), max(0, lines - VISIBLE_LINES)


def saved_excerpt(text):
    return text[-SAVED_CHARS:]


def read_saved_excerpt(path):
    """Read only a bounded UTF-8 tail, even if an old log is unusually large."""
    byte_limit = SAVED_CHARS * 4
    with path.open("rb") as file:
        file.seek(0, 2)
        offset = max(0, file.tell() - byte_limit)
        file.seek(offset)
        data = file.read(byte_limit)
    # If the byte window begins in a UTF-8 sequence, omit only its partial
    # prefix; still report invalid UTF-8 elsewhere instead of silently hiding it.
    if offset:
        first = 0
        while first < min(3, len(data)) and data[first] & 0xC0 == 0x80:
            first += 1
        data = data[first:]
    return saved_excerpt(data.decode("utf-8"))
