"""Draw Dockside's boat, zeppelin and tram: python tools/make_art.py (needs Pillow).

All face right, on a 64x64 transparent TGA, the format WoW reads.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

MEDIA = Path(__file__).resolve().parent.parent / "Dockside" / "Media"
SIZE, SCALE = 64, 8

OUTLINE = (38, 24, 14, 255)
WOOD, WOOD_LIGHT = (122, 74, 38, 255), (168, 108, 58, 255)
SAIL, SAIL_SHADE = (240, 228, 200, 255), (208, 190, 154, 255)
METAL, METAL_DARK, GLOW = (150, 152, 160, 255), (88, 92, 104, 255), (255, 226, 140, 255)
GOLD, RED = (232, 184, 72, 255), (176, 44, 36, 255)


def curve(a, b, c, steps=24):
    """Points on the quadratic curve from a to c, pulled towards b."""
    return [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r for p, q, r in zip(a, b, c))
            for t in (i / steps for i in range(steps + 1))]


class Picture:
    def __init__(self):
        self.image = Image.new("RGBA", (SIZE * SCALE,) * 2, (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)

    def shape(self, points, fill, outline=1.6):
        points = [(x * SCALE, y * SCALE) for x, y in points]
        self.draw.polygon(points, fill=fill)
        if outline:
            self.draw.line(points + points[:2], fill=OUTLINE, width=round(outline * SCALE), joint="curve")

    def line(self, points, fill, width):
        self.draw.line([(x * SCALE, y * SCALE) for x, y in points], fill=fill, width=round(width * SCALE), joint="curve")

    def save(self, name):
        small = self.image.resize((SIZE, SIZE), Image.LANCZOS)
        small.save(MEDIA / name, compression=None)


def boat():
    p = Picture()
    p.line([(28, 6), (28, 46)], OUTLINE, 3)                                     # mast
    p.line([(44, 45), (60, 36)], OUTLINE, 2.6)                                  # bowsprit
    p.shape([(28, 4), (17, 7), (28, 11)], RED, 1.2)                             # flag
    p.shape(curve((30, 11), (50, 22), (47, 40)) + curve((47, 40), (38, 36), (30, 40)), SAIL)
    p.shape(curve((26, 14), (22, 28), (26, 40)) + curve((26, 40), (17, 36), (9, 39)) + curve((9, 39), (20, 28), (26, 14)), SAIL_SHADE)
    p.shape([(4, 40), (13, 40), (15, 44), (57, 44)] + curve((57, 44), (52, 58), (42, 59)) + [(16, 59)]
            + curve((16, 59), (7, 56), (4, 40)), WOOD)
    p.line([(8, 48), (54, 48)], WOOD_LIGHT, 2.4)
    p.line([(10, 52.5), (51, 52.5)], GOLD, 1.4)
    p.save("Boat.tga")


def zeppelin():
    p = Picture()
    p.shape([(3, 12), (15, 20), (15, 34), (3, 42), (8, 27)], RED)               # tail
    body = curve((8, 27), (14, 8), (36, 8)) + curve((36, 8), (56, 9), (61, 27))
    p.shape(body + [(x, 54 - y) for x, y in reversed(body)], SAIL)
    p.shape(curve((10, 32), (36, 36), (60, 31)) + curve((60, 31), (54, 45), (36, 46)) + curve((36, 46), (16, 45), (10, 32)), SAIL_SHADE, 0)
    for x, bend in ((22, 16), (36, 36), (49, 55)):
        p.line(curve((x + (36 - x) * 0.12, 10), (bend, 27), (x + (36 - x) * 0.12, 44)), WOOD_LIGHT, 1.4)
    p.line(body + list(reversed([(x, 54 - y) for x, y in body])), OUTLINE, 1.6)
    p.line([(26, 45), (28, 51)], OUTLINE, 1.6)
    p.line([(46, 45), (44, 51)], OUTLINE, 1.6)
    p.shape([(22, 50), (50, 50)] + curve((50, 50), (48, 59), (40, 60)) + [(28, 60)] + curve((28, 60), (23, 58), (22, 50)), WOOD)
    p.line([(25, 54), (47, 54)], GOLD, 1.4)
    p.save("Zeppelin.tga")


def tram():
    p = Picture()
    p.shape([(4, 24), (48, 24)] + curve((48, 24), (58, 27), (61, 44)) + [(61, 50), (4, 50)], METAL)   # car
    p.shape([(2, 19), (50, 19), (53, 25), (2, 25)], WOOD)                                              # roof
    for x in (9, 21, 33):
        p.shape([(x, 29), (x + 8, 29), (x + 8, 38), (x, 38)], GLOW, 1.2)
    p.shape([(45, 29), (50, 29)] + curve((50, 29), (54, 32), (56, 38)) + [(45, 38)], GLOW, 1.2)        # windscreen
    p.line([(5, 43.5), (60, 43.5)], GOLD, 2)
    for x in (14, 30, 48):
        ring = [(x + 6 * math.cos(a / 12 * math.pi), 53 + 6 * math.sin(a / 12 * math.pi)) for a in range(25)]
        p.shape(ring, METAL_DARK)
        p.shape([(x + (a - x) * 0.3, 53 + (b - 53) * 0.3) for a, b in ring], GOLD, 0)
    p.save("Tram.tga")


if __name__ == "__main__":
    MEDIA.mkdir(exist_ok=True)
    boat()
    zeppelin()
    tram()
