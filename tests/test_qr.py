"""lib/qr.py: the QR code of the library's address."""
import pytest

from lib import qr


def test_check_bytes_match_the_standard_example():
    # ISO/IEC 18004 worked example (version 1-M, "01234567")
    data = [0x10, 0x20, 0x0C, 0x56, 0x61, 0x80, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11]
    assert qr._check_bytes(data, 10) == [0xA5, 0x24, 0xD4, 0xC1, 0xED, 0x36, 0xC7, 0x87, 0x2C, 0x55]


@pytest.mark.parametrize("length, size", [(17, 21), (18, 25), (32, 25), (33, 29), (53, 29), (78, 33), (106, 37)])
def test_the_size_grows_with_the_text(length, size):
    grid = qr.matrix("a" * length)
    assert len(grid) == size and all(len(row) == size for row in grid)
    for top, left in ((0, 0), (0, size - 7), (size - 7, 0)):
        assert all(grid[top][left:left + 7]) and grid[top + 3][left + 3] and not grid[top + 1][left + 1]


def test_too_long_is_refused():
    with pytest.raises(ValueError):
        qr.matrix("a" * 107)


def test_svg_has_the_white_margin():
    size, path = qr.svg_path("http://192.168.1.50/biblioteca")
    assert size == 25 + 8 and path.startswith("M4 4h1v1h-1z")
