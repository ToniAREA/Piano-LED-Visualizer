"""A small QR code generator (byte mode, error level L, versions 1 to 5: up to 106 bytes),
enough for an address in the home network. Follows ISO/IEC 18004."""

DATA = {1: 19, 2: 34, 3: 55, 4: 80, 5: 108}    # data bytes per version, one block at level L
CHECK = {1: 7, 2: 10, 3: 15, 4: 20, 5: 26}     # error-correction bytes
MASKS = (
    lambda r, c: (r + c) % 2 == 0, lambda r, c: r % 2 == 0,
    lambda r, c: c % 3 == 0, lambda r, c: (r + c) % 3 == 0,
    lambda r, c: (r // 2 + c // 3) % 2 == 0, lambda r, c: r * c % 2 + r * c % 3 == 0,
    lambda r, c: (r * c % 2 + r * c % 3) % 2 == 0, lambda r, c: ((r + c) % 2 + r * c % 3) % 2 == 0)


def _multiply(a, b):
    out = 0
    while b:
        if b & 1:
            out ^= a
        a = (a << 1) ^ (0x11D if a & 0x80 else 0)
        b >>= 1
    return out


def _check_bytes(data, count):
    """Reed-Solomon remainder over GF(256)."""
    generator, root = [1], 1
    for _ in range(count):
        generator = [a ^ _multiply(b, root) for a, b in zip(generator + [0], [0] + generator)]
        root = _multiply(root, 2)
    rest = list(data) + [0] * count
    for i in range(len(data)):
        lead = rest[i]
        for j, g in enumerate(generator):
            rest[i + j] ^= _multiply(g, lead)
    return rest[len(data):]


def _codewords(text, version):
    bits = "0100" + format(len(text), "08b") + "".join(format(b, "08b") for b in text)
    room = DATA[version] * 8
    bits += "0" * min(4, room - len(bits))
    bits += "0" * (-len(bits) % 8)
    data = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    data += [0xEC if i % 2 == 0 else 0x11 for i in range(DATA[version] - len(data))]
    return data + _check_bytes(data, CHECK[version])


def _patterns(version):
    """The fixed parts: {(row, column): dark}, with the format area reserved."""
    size, fixed = 17 + 4 * version, {}
    for top, left in ((0, 0), (0, size - 7), (size - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= top + r < size and 0 <= left + c < size:
                    ring = max(abs(r - 3), abs(c - 3))
                    fixed[top + r, left + c] = ring in (0, 1, 3)
    if version > 1:
        for r in range(-2, 3):
            for c in range(-2, 3):
                fixed[size - 7 + r, size - 7 + c] = max(abs(r), abs(c)) != 1
    for i in range(8, size - 8):
        fixed[6, i] = fixed[i, 6] = i % 2 == 0
    for i in range(9):
        fixed.setdefault((8, i), False)
        fixed.setdefault((i, 8), False)
    for i in range(8):
        fixed.setdefault((8, size - 1 - i), False)
        fixed.setdefault((size - 1 - i, 8), False)
    fixed[size - 8, 8] = True
    return size, fixed


def _put_format(grid, size, mask):
    value = (0b01 << 3) | mask           # 01 = level L
    rest = value << 10
    for i in range(14, 9, -1):
        if rest >> i & 1:
            rest ^= 0b10100110111 << (i - 10)
    bits = ((value << 10) | rest) ^ 0b101010000010010
    for i in range(15):
        dark = bool(bits >> i & 1)
        if i < 8:
            grid[i + (i > 5)][8] = dark
            grid[8][size - 1 - i] = dark
        else:
            grid[8][7 if i == 8 else 14 - i] = dark
            grid[size - 15 + i][8] = dark


def _penalty(grid):
    """How hard a pattern is to read: long runs, 2x2 blocks, false finders, imbalance."""
    size, score = len(grid), 0
    for lines in (grid, list(zip(*grid))):
        for line in lines:
            text = "".join("1" if d else "0" for d in line)
            run = 1
            for a, b in zip(text, text[1:] + "x"):
                if a == b:
                    run += 1
                else:
                    score += run - 2 if run >= 5 else 0
                    run = 1
            score += 40 * sum(text.startswith(p, i) for p in ("10111010000", "00001011101") for i in range(size))
    score += 3 * sum(grid[r][c] == grid[r + 1][c] == grid[r][c + 1] == grid[r + 1][c + 1]
                     for r in range(size - 1) for c in range(size - 1))
    dark = sum(map(sum, grid)) / size ** 2
    return score + 10 * int(abs(dark - 0.5) * 20)


def matrix(text):
    """The code as rows of booleans (True is dark), without the white margin."""
    data = text.encode("utf-8")
    version = next((v for v in DATA if len(data) + 2 <= DATA[v]), None)
    if version is None:
        raise ValueError("too long for a QR code")
    size, fixed = _patterns(version)
    bits = iter("".join(format(b, "08b") for b in _codewords(data, version)))
    places, up = [], True
    for right in range(size - 1, 0, -2):
        if right <= 6:
            right -= 1                   # the column of the timing pattern is skipped
        for r in (range(size - 1, -1, -1) if up else range(size)):
            places += [(r, c) for c in (right, right - 1) if (r, c) not in fixed]
        up = not up
    values = {place: next(bits, "0") == "1" for place in places}
    best = None
    for number, mask in enumerate(MASKS):
        grid = [[fixed[r, c] if (r, c) in fixed else values[r, c] != mask(r, c) for c in range(size)]
                for r in range(size)]
        _put_format(grid, size, number)
        score = _penalty(grid)
        if best is None or score < best[0]:
            best = (score, grid)
    return best[1]


def svg_path(text):
    """(side, path): dark squares as an SVG path, with the 4-module white margin included."""
    grid = matrix(text)
    path = "".join(f"M{c + 4} {r + 4}h1v1h-1z" for r, row in enumerate(grid) for c, dark in enumerate(row) if dark)
    return len(grid) + 8, path
