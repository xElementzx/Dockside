"""An independent encoder for Nauticus messages, written from the plan."""
import string

DIGITS = ("".join(c for c in string.digits + string.ascii_uppercase + string.ascii_lowercase if c not in "Ss")
          + "!\"#$&'()*+-./;<=>?@[\\]^_`{}~"
          + "".join(map(chr, [*range(1, 9), 11, 12, *range(14, 32), 127])))
assert len(DIGITS) == 117


def number(n):
    out = ""
    while True:
        n, digit = divmod(n, 117)
        out += DIGITS[digit]
        if not n:
            return out


def checksum(text):
    data = text.encode("latin-1")
    size, c = len(data), 1
    for i in range(0, size, 3):
        second = data[i + 1] if i + 1 < size else size - (i + 1) + 256
        third = data[i + 2] if i + 2 < size else size - (i + 1) + 256
        c = (c * 8161) % 4294967279 + data[i] * 16776193 + second * 8372226 + third * 3932164
    return c % 4294967291


def message(entries, version=4):
    """entries: list of (route, since_ms or None, *extra already-encoded fields)."""
    parts = []
    for route, since, *extra in entries:
        parts.append(":".join([number(route)] + ([number(since)] if since is not None else []) + extra))
    body = ",".join(parts)
    return f"KWN4 {version} {body} {number(checksum(body))}"
