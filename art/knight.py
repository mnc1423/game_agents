"""Makes the Knight's picture with eight directions from his five walking pictures.

    python art/knight.py

He was the first hero with eight directions. His pictures need repairs of their own, so he is not in HEROES of turns.py.
Reads art/nb3/knight/raw and writes art/characters/knight-turns.png. Needs Pillow and NumPy. The pictures are not in the
repository.
"""
import numpy as np
from PIL import Image

from turns import INK, LOW, MIRROR, ORDER, ROOT, TALL, WIDE, common, scale, smooth, steps

RAW = ROOT / "nb3" / "knight" / "raw"
STAND = dict(S=2, SE=3, E=2, NE=1, N=1)
# For each open eye its first row and its columns. Closed, it is skin with a dark line below.
EYES = dict(S=(19, ((32, 34), (39, 40))), SE=(20, ((34, 36), (41, 42))), E=(19, ((38, 40),)))
SIDES = ((0, 1), (1, 0), (0, -1), (-1, 0))


def light(c):
    return (c[..., 3] > 0) & (c[..., :3].max(-1) >= 75)


def beside(mask, ways=SIDES):
    return np.logical_or.reduce([np.roll(mask, way, (0, 1)) for way in ways])


def clean(c, dark=48):
    """Removes magenta rims and draws one closed dark line around the figure."""
    c = c.astype(int)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    c[(c[..., 3] > 0) & (np.minimum(r, b) - g > 22) & ~((r > 110) & (b < r * .6))] = 0
    lit = light(c)
    c[beside(lit) & (c[..., 3] == 0)] = (*INK, 255)
    c[(c[..., 3] > 0) & (c[..., :3].max(-1) < dark)] = (*INK, 255)
    # Dark dots that touch nothing light are left over from a double line.
    near = beside(light(c), [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1)])
    c[(c[..., 3] > 0) & ~near & (c[..., :3] == INK).all(-1) & beside(c[..., 3] == 0)] = 0
    return c


def painted(cells, colors, kinds):
    """The same cells with one small set of colors. Also returns how to give it to others."""
    dots = np.concatenate([c[c[..., 3] > 0][:, :3] for c in colors]).astype(np.uint8)
    palette = Image.fromarray(dots[None]).quantize(kinds, method=Image.Quantize.MAXCOVERAGE, kmeans=2, dither=0)

    def paint(c):
        flat = np.array(Image.fromarray(c[..., :3].astype(np.uint8)).quantize(palette=palette, dither=0).convert("RGB"))
        flat[(c[..., :3] == INK).all(-1)] = INK
        return np.dstack([flat * (c[..., 3:] > 0), c[..., 3]]).astype(np.uint8)
    return [paint(c) for c in cells], paint


def sword(drawings):
    """In the side view the blade got lost in four steps. It comes from the third one."""
    blade = [(y, x, drawings[2][y, x].copy()) for y in range(29, 42) for x in range(18, 32)
             if (y <= 33 or x >= 22) and drawings[2][y, x, 3]]
    drawings[4][32:38, 24:] = 0
    drawings[6][33:40, 22:] = 0
    for n, (right, up) in {3: (5, 1), 4: (6, 1), 5: (5, 0), 6: (3, 1)}.items():
        for y, x, color in blade:
            drawings[n][y - up, x + right] = color
    return drawings


def straight(way, dot):
    """The rows S, E, NE and N."""
    drawings = list(steps(RAW / f"walk_{way}.png", dot, (2, -1)))
    drawings = [np.pad(d, ((0, 0), (0, 8), (0, 0))) for d in drawings]
    if way == "E":
        drawings = sword(drawings)
    if dot == 9:
        drawings = [scale(d, 1.25) for d in drawings]
    left = WIDE // 2 - 20
    return [clean(np.pad(d[:60, :48], ((4, TALL - 64), (left, WIDE - 48 - left), (0, 0)))) for d in drawings]


def middle(cell):
    columns = np.argwhere(cell[:28, :, 3] > 0)[:, 1]
    return (columns.min() + columns.max()) / 2


# The front side came first, from a picture with dots of another size. Where the dots begin differs from step to step.
# Keep the original pitch search rounding so samples on integer boundaries fall on the same side.
PITCH = np.arange(5.5, 9.5, .02)[86]
BEGIN = ((-5.22, -2.22), (-4.22, -1.62), (-5.22, -2.02), (-.82, -2.22), (-.42, -2.22), (-4.02, -1.62), (-.42, -2.02), (-1.02, -2.22))
HIP = 45


def angled():
    """The row SE."""
    a = np.array(Image.open(RAW / "knight_walking.png").convert("RGB")).astype(int)
    high, wide = a.shape[0] // 2, a.shape[1] // 4
    cells = []
    for n, (top, left) in enumerate(BEGIN):
        b = a[n // 4 * high:(n // 4 + 1) * high, n % 4 * wide:(n % 4 + 1) * wide]
        cell = np.zeros((TALL, 64, 4), int)
        for j in range(int(high / PITCH) + 2):
            for i in range(int(wide / PITCH) + 2):
                y = round(top + PITCH, 2) + PITCH * (j - 1)
                x = round(left + PITCH, 2) + PITCH * (i - 1)
                dots = b[max(0, int(y + 2)):int(y + PITCH - 1), max(0, int(x + 2)):int(x + PITCH - 1)].reshape(-1, 3)
                row, column = j + round(top / PITCH) + 4, i + round(left / PITCH) + 10
                if len(dots) < 4 or not 0 <= row < TALL:
                    continue
                red, green, blue = color = np.median(dots, 0)
                if not (red > 150 and blue > 140 and green < min(red, blue) - 60):
                    cell[row, column] = (*color, 255)
        cells.append(cell)
    # The far shoulder and hand are gray in three steps. They come from a step where they are not.
    for c in cells:
        c[(c[..., 3] > 0) & (np.minimum(c[..., 0], c[..., 2]) - c[..., 1] > 22) & ~((c[..., 0] > 110) & (c[..., 2] < c[..., 0] * .6))] = 0
    good, (top, left) = cells[5].copy(), corner(cells[5])
    for n in (0, 1, 7):
        row, column = corner(cells[n])
        for y in range(17, 34):
            for x in range(21 if y >= 23 else 23, 40):
                if y < 30 or x >= 28:
                    cells[n][row + y, column + x] = good[top + y, left + x]
    cells = [clean(c, 44) for c in cells]
    cells, _ = painted(cells, cells, 48)
    return [np.pad(lowered(c) if n in LOW else c, ((0, 0), (4, 4), (0, 0))).astype(int) for n, c in enumerate(cells)]


def corner(cell):
    """The top of the head and its left edge."""
    spot = np.argwhere(cell[..., 3] > 0)
    top = spot[:, 0].min()
    return top, spot[spot[:, 0] < top + 18][:, 1].min()


def lowered(cell):
    """Head and body one dot down while the legs are apart. The hip gives way, cape and sword move whole."""
    out = cell.copy()
    out[1:HIP + 1], out[0] = cell[:HIP], 0
    for side in (slice(0, 20), slice(40, 64)):
        out[:, side] = np.roll(cell[:, side], 1, 0)
    out[50:, 40:44] = cell[50:, 40:44]  # the front toe stays on the ground
    return out


def shut(cell, way, skin):
    cell = cell.copy()
    row, eyes = EYES[way]
    for left, right in eyes:
        cell[row:row + 3, left:right + 1] = skin
        cell[row + 3, left:right + 1] = (*INK, 255)
    if way == "SE":
        cell[row, 37] = skin
    return cell


def sitting(paint):
    sit = np.array(Image.open(ROOT / "characters" / "knight-sit.png").convert("RGBA"))
    sit = np.pad(sit[np.argwhere(sit[..., 3])[:, 0].min():], ((1, 1), (1, 1), (0, 0)))
    # Dividing after multiplication keeps the original rounding at sample boundaries.
    big = smooth(smooth(smooth(sit)))
    height, width = (round(size * 1.12) for size in sit.shape[:2])
    sit = np.zeros((height, width, 4), np.uint8)
    edges = [int(i * 8 / 1.12) for i in range(max(height, width) + 1)]
    for y in range(height):
        for x in range(width):
            dots = big[edges[y]:edges[y + 1], edges[x]:edges[x + 1]]
            color = common(dots.reshape(-1, 4))
            if color is not None:
                sit[y, x] = (*color[:3], 255)
    sit = paint(clean(np.pad(sit, ((3, 3), (3, 3), (0, 0)))))
    spot = np.argwhere(sit[..., 3] > 0)
    sit = sit[spot[:, 0].min():spot[:, 0].max() + 1]
    head = np.argwhere(sit[:20, :, 3] > 0)[:, 1]
    left = 35 - (head.min() + head.max()) // 2
    cell = np.zeros((TALL, WIDE, 4), np.uint8)
    cell[60 - len(sit):60, left:left + sit.shape[1]] = sit
    return cell


def build():
    rows = {way: straight(way, 7.2 if way == "NE" else 9) for way in ("S", "E", "NE", "N")}
    side = angled()
    move = round(np.mean([middle(c) for c in rows["S"]]) - middle(side[2]))
    rows["SE"] = [np.roll(c, (-1, move), (0, 1)) for c in side]
    _, paint = painted([], [c for way in ORDER[:5] for c in rows[way]], 56)
    rows = {way: [paint(c) for c in cells] for way, cells in rows.items()}
    skin = rows["S"][2][21, 37].copy()
    for way, cells in rows.items():
        still = cells[STAND[way]]
        cells.append(shut(still, way, skin) if way in EYES else still)
    rows["SE"].append(sitting(paint))
    for way, other in MIRROR.items():
        rows[way] = [c[:, ::-1] for c in rows[other]]
    sheet = Image.new("RGBA", (WIDE * 10, TALL * 8))
    for r, way in enumerate(ORDER):
        for n, cell in enumerate(rows[way]):
            sheet.paste(Image.fromarray(cell), (n * WIDE, r * TALL))
    return sheet


if __name__ == "__main__":
    target = ROOT / "characters" / "knight-turns.png"
    build().save(target, optimize=True)
    print(target)
