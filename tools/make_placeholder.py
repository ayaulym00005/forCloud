"""Заглушка A-DRAW: assets/textures/drawing_placeholder.png (480×320, «DRAW»).
Только стандартная библиотека. Настоящий рисунок пользователь кладёт в assets/textures/drawing.png."""
import math
import struct
import zlib
from pathlib import Path

W, H = 480, 320
OUT = Path(__file__).resolve().parent.parent / "assets" / "textures" / "drawing_placeholder.png"

FONT = {  # 5×7
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
}


def main():
    px = [[(246, 240, 222)] * W for _ in range(H)]

    def put(x, y, c):
        if 0 <= x < W and 0 <= y < H:
            px[y][x] = c

    # «светлячок»: жёлтое брюшко-свечение + тёмное тело, как восковые мелки (неровные края)
    cx, cy = 140, 150
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - cx - 30, y - cy)
            if d < 70 + 6 * math.sin(x * 0.7) * math.sin(y * 0.5):
                put(x, y, (255, 214, 90))
            dd = math.hypot((x - cx + 30) / 1.4, y - cy)
            if dd < 38 + 3 * math.sin(x * 1.3 + y):
                put(x, y, (70, 60, 90))
    # текст DRAW
    x0, y0 = 250, 115
    for i, ch in enumerate("DRAW"):
        for r, row in enumerate(FONT[ch]):
            for c, bit in enumerate(row):
                if bit == "1":
                    for yy in range(11):
                        for xx in range(7):
                            put(x0 + i * 42 + c * 7 + xx, y0 + r * 11 + yy, (220, 60, 40))
    raw = b"".join(b"\x00" + bytes(v for p in row for v in p) for row in px)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
