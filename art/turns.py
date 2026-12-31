"""Turns five walking pictures from Nano Banana or GPT into one sheet with eight directions.

    python art/turns.py cleric

Reads art/nb3/<name>/raw/walk_{S,SE,E,NE,N}.png (two rows of four steps on magenta) and writes
art/characters/<name>-turns.png. Needs Pillow and NumPy. The pictures are not in the repository.
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).parent
INK = (20, 14, 28)
WIDE, TALL, FOOT = 72, 70, 59
ORDER = "S SE E NE N NW W SW".split()
MIRROR = {"NW": "NE", "W": "E", "SW": "SE"}
LOW = (0, 1, 4, 5)  # steps with the legs apart, when head and body come down by one dot

# dot: picture pixels per dot. grow: dots in the game per dot in the picture. bob: the row, counted from the top of the
# figure, that gives way when the body comes down. Pictures that already move up and down have none.
# steady: a step and a number of rows. These rows are the same in every step, so that the face does not flicker.
# plain: rows at the back of the hood without the crease that looked like a smile.
# stand: the step used for standing, as in TURN.stand of pages/stage.js. eyes: for each open eye in that step its first
# row, its columns and a dot of skin.
# again: a step drawn with the wrong foot in front, and the one that takes its place.
GPT = 1448 / 160  # GPT's pictures have no star and are 160 dots wide
HEROES = {
    "cleric": {
        "S": dict(dot=864 / 123, stand=2, steady=(2, 40), bob=34, eyes=((18, 31, 35, (21, 36)), (18, 38, 41, (21, 36)))),
        "SE": dict(dot=7.2, stand=3, bob=34, eyes=((21, 35, 37, (25, 38)), (21, 41, 42, (25, 38)))),
        "E": dict(dot=9, grow=1.25, stand=2, steady=(6, 20), bob=34, eyes=((21, 40, 42, (25, 40)),)),
        "NE": dict(dot=864 / 126, stand=1),
        "N": dict(dot=9, grow=1.25, stand=1, steady=(2, 24), bob=34, plain=(11, 15)),
    },
    "wizard": {
        "S": dict(dot=9, grow=1.25, stand=2, steady=(2, 34), bob=34, eyes=((19, 32, 34, (23, 36)), (19, 40, 41, (23, 36)))),
        "SE": dict(dot=9, grow=1.25, stand=3, steady=(3, 28), bob=34, eyes=((21, 35, 37, (25, 38)), (21, 41, 42, (25, 38)))),
        "E": dict(dot=7.2, stand=2, steady=(2, 17), bob=34, eyes=((20, 39, 42, (24, 41)),)),
        "NE": dict(dot=864 / 126, stand=1),
        "N": dict(dot=GPT, stand=1, bob=34, again={4: 3}),
    },
    "ranger": {
        "S": dict(dot=GPT, stand=2, steady=(2, 15), bob=34, eyes=((19, 32, 34, (24, 36)), (19, 39, 42, (24, 36)))),
        "SE": dict(dot=GPT, stand=3, steady=(3, 14), bob=34, eyes=((20, 36, 38, (24, 38)), (20, 41, 42, (24, 38)))),
        "E": dict(dot=GPT, stand=2, steady=(2, 14), bob=34, again={4: 3}, eyes=((21, 39, 40, (25, 41)),)),
        "NE": dict(dot=GPT, stand=1),
        "N": dict(dot=GPT, stand=1, bob=34),
    },
}


# The star Gemini puts on its pictures: half its height for every column from the middle.
ALPHA = .302
STAR = [*range(12), 6, 5, 5, 4, 3, 3, 2, 2, 2, 1, 1, 1] + [-1] * 13


def unstar(a):
    """Takes the half transparent white star out of the lower right corner."""
    a = a.copy()
    for dy in range(-36, 37):
        for dx in range(-36, 37):
            u, v = max(abs(dx), abs(dy)), min(abs(dx), abs(dy))
            if v <= STAR[u]:
                a[744 + dy, 1032 + dx] = np.clip((a[744 + dy, 1032 + dx] - ALPHA * 255) / (1 - ALPHA), 0, 255)
    return a


def smooth(a):
    """Doubles a drawing and rounds its corners, so that it can be scaled without losing thin lines (EPX)."""
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)))
    up, down, left, right = p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]
    near = lambda x, y: np.abs(x.astype(int) - y.astype(int)).sum(-1) < 40
    out = np.repeat(np.repeat(a, 2, 0), 2, 1)
    corner = ~near(left, right) & ~near(up, down)
    for y, x, one, two in ((0, 0, up, left), (0, 1, up, right), (1, 0, down, left), (1, 1, down, right)):
        take = corner & near(one, two)
        out[y::2, x::2][take] = one[take]
    return out


def common(dots):
    """The color most of these dots have. None when most are empty."""
    kinds, count = np.unique(dots // 24, axis=0, return_counts=True)
    color = dots[(dots // 24 == kinds[count.argmax()]).all(1)].mean(0)
    return color if color[3] > 127 else None


def scale(a, grow):
    big, step = smooth(smooth(smooth(a))), 8 / grow
    out = np.zeros((round(a.shape[0] * grow), round(a.shape[1] * grow), 4), np.uint8)
    for y in range(out.shape[0]):
        for x in range(out.shape[1]):
            color = common(big[int(y * step):int((y + 1) * step), int(x * step):int((x + 1) * step)].reshape(-1, 4))
            if color is not None:
                out[y, x] = (*color[:3], 255)
    return out


def steps(path, dot, inner=None):
    """Eight drawings with one pixel per dot, without the magenta. inner: which part of a dot counts, from its two ends."""
    a = np.array(Image.open(path).convert("RGB")).astype(float)
    if a.shape[1] == 1152:
        a = unstar(a)
    high, wide = a.shape[0] // 2, a.shape[1] // 4
    first, last = inner or (dot * .22 + .5, 1 - dot * .22)
    for n in range(8):
        b = a[n // 4 * high:(n // 4 + 1) * high, n % 4 * wide:(n % 4 + 1) * wide]
        out = np.zeros((round(high / dot), round(wide / dot), 4), np.uint8)
        for y in range(out.shape[0]):
            for x in range(out.shape[1]):
                r, g, bl = np.median(b[int(y * dot + first):int((y + 1) * dot + last), int(x * dot + first):int((x + 1) * dot + last)].reshape(-1, 3), 0)
                if not (r > 150 and bl > 140 and g < min(r, bl) - 60):
                    out[y, x] = (r, g, bl, 255)
        yield out


def around(mask):
    return np.logical_or.reduce([np.roll(mask, s, (0, 1)) for s in ((0, 1), (1, 0), (0, -1), (-1, 0))])


def clean(c):
    """Removes magenta rims and draws one closed dark line around the figure."""
    c = c.astype(int)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    pink = (c[..., 3] > 0) & (np.minimum(r, b) - g > 22) & ~((r > 110) & (b < r * .42))
    outside = c[..., 3] == 0
    c[pink & (around(outside) | (g < 60) & (r > 150))] = 0
    rest = pink & (c[..., 3] > 0)
    c[rest] = (*INK, 255)
    light = (c[..., 3] > 0) & (c[..., :3].max(-1) >= 75)
    c[around(light) & (c[..., 3] == 0)] = (*INK, 255)
    c[(c[..., 3] > 0) & (c[..., :3].max(-1) < 66)] = (*INK, 255)
    near = np.zeros_like(light)
    for y in (-1, 0, 1):
        for x in (-1, 0, 1):
            near |= np.roll(light, (y, x), (0, 1))
    ink = (c[..., 3] > 0) & (c[..., :3] == INK).all(-1)
    c[ink & ~near & around(c[..., 3] == 0)] = 0
    return c


def place(drawings, look):
    """Puts eight steps into cells: the head in the middle, the lowest foot on the ground."""
    drawings = [clean(np.pad(d, ((3, 3), (3, 3), (0, 0)))) for d in drawings]
    foot = max(np.argwhere(d[..., 3])[:, 0].max() for d in drawings)
    tops = [np.argwhere(d[..., 3])[:, 0].min() for d in drawings]
    middle = np.median([np.argwhere(d[t:t + 3, :, 3])[:, 1].mean() for d, t in zip(drawings, tops)])
    cells, heads = [], []
    for n, d in enumerate(drawings):
        cell = np.zeros((TALL, WIDE, 4), int)
        dy, dx = FOOT - foot, round(WIDE / 2 - middle)
        for y, x in np.argwhere(d[..., 3]):
            cell[y + dy, x + dx] = d[y, x]
        top = tops[n] + dy
        cells.append(cell)
        heads.append(top)
    for n, (cell, top) in enumerate(zip(cells, heads)):
        if "steady" in look and n != look["steady"][0]:
            step, rows = look["steady"]
            cell[:top + rows] = 0
            cell[top:top + rows] = cells[step][heads[step]:heads[step] + rows]
    for n, (cell, top) in enumerate(zip(cells, heads)):
        for y in range(*look.get("plain", (0, 0))):
            cell[top + y, WIDE // 2 - 7:WIDE // 2 + 7] = cell[top + 8, WIDE // 2]
        if "bob" in look and n in LOW:
            hip = top + look["bob"]
            cell[top + 1:hip + 1] = cell[top:hip].copy()
            cell[top] = 0
        yield cell


def shut(cell, eyes):
    """Closes the eyes: skin where they were and a dark line below."""
    cell = cell.copy()
    for row, left, right, skin in eyes:
        cell[row:row + 4, left:right + 1] = cell[skin]
        cell[row + 3 - (row == 18), left:right + 1] = (*INK, 255)
    return cell


def build(name):
    missing = [way for way in ORDER[:5] if way not in HEROES[name]]
    if missing:
        sys.exit(f"No pictures of {name} yet for " + ", ".join(missing))
    rows = {}
    for way, look in HEROES[name].items():
        drawings = list(steps(ROOT / "nb3" / name / "raw" / f"walk_{way}.png", look["dot"]))
        for wrong, right in look.get("again", {}).items():
            drawings[wrong] = drawings[right].copy()
        if "grow" in look:
            drawings = [scale(d, look["grow"]) for d in drawings]
        cells = list(place(drawings, look))
        rows[way] = cells + [shut(cells[look["stand"]], look.get("eyes", ()))]
    sit = np.array(Image.open(ROOT / "characters" / f"{name}-sit.png").convert("RGBA"))
    spot = np.argwhere(sit[..., 3])
    sit = scale(np.pad(sit[spot[:, 0].min():], ((1, 1), (1, 1), (0, 0))), 1.12)
    rows["SE"].append(next(place([sit], {})))
    for way, other in MIRROR.items():
        rows[way] = [cell[:, ::-1] for cell in rows[other]]
    colors = np.concatenate([c[c[..., 3] > 0][:, :3] for way in ORDER[:5] for c in rows[way]]).astype(np.uint8)
    palette = Image.fromarray(colors[None]).quantize(56, method=Image.Quantize.MAXCOVERAGE, kmeans=2, dither=0)
    sheet = Image.new("RGBA", (WIDE * 10, TALL * 8))
    for r, way in enumerate(ORDER):
        for n, cell in enumerate(rows[way]):
            flat = Image.fromarray(cell[..., :3].astype(np.uint8)).quantize(palette=palette, dither=0)
            dots = np.array(flat.convert("RGB"))
            dots[(cell[..., :3] == INK).all(-1)] = INK
            dots[cell[..., 3] == 0] = 0
            sheet.paste(Image.fromarray(np.dstack([dots, cell[..., 3]]).astype(np.uint8)), (n * WIDE, r * TALL))
    return sheet


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in HEROES:
        sys.exit("Usage: python art/turns.py " + "|".join(HEROES))
    target = ROOT / "characters" / f"{sys.argv[1]}-turns.png"
    build(sys.argv[1]).save(target, optimize=True)
    print(target)
