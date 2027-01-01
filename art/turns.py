"""Turns five walking pictures from Nano Banana or GPT into one sheet with eight directions.

    python art/turns.py cleric

Reads art/nb3/<name>/raw/walk_{S,SE,E,NE,N}.png (two rows of four steps on magenta) and writes
art/characters/<name>-turns.png. With `poses` before the name it makes art/characters/<name>-poses.png from poses.png and
more.png in the same folder instead. First row: asleep, sitting, eating, reading, ready to act and acting. Second row:
sitting, ready and acting seen from behind, then caring, gathering and working. With `fight` it makes
art/characters/<name>-fight.png from fight_front.png and fight_back.png, eight steps each. With `bed`
it makes art/characters/<name>-bed.png from bed.png and between.png: twelve steps of going to sleep, after `poses`.
With `moves` it makes art/characters/<name>-moves.png from moves.png and falls.png: drinking, cheering, collapsing and second
steps, after `poses` and the walk. With `roll` it makes art/characters/<name>-roll.png from roll.png: six steps of a dodge
roll. Needs Pillow and NumPy. The pictures are not in the repository.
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
# whole: the middle of the whole figure goes into the middle of a cell instead of the head, for whoever walks on four legs.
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
    # Attackers. They only walk and fight.
    "bandit": {way: dict(dot=GPT, stand=2) for way in ORDER[:5]},
    "wolf": {way: dict(dot=1448 / 200, stand=1, whole=True) for way in ORDER[:5]},
}
HEROES["wolf"]["S"]["grow"] = .86

# Where the middle of the body is in each of the six poses of the two pictures, in dots from the left of its part.
POSES = {
    "wizard": ((24, 27, 27, 28, 28, 21), (26, 23, 21, 28, 27, 23)),
    "knight": ((24, 27, 27, 27, 27, 19), (26, 24, 23, 27, 26, 25)),
    "cleric": ((24, 28, 28, 28, 27, 25), (24, 21, 22, 26, 27, 25)),
    "ranger": ((24, 26, 26, 26, 23, 24), (26, 24, 25, 27, 26, 25)),
}
PARTS = (0, 53, 104, 160)  # where the three columns begin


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


def steps(path, dot, inner=None, grid=(2, 4)):
    """The drawings with one pixel per dot, without the magenta. inner: which part of a dot counts, from its two ends."""
    a = np.array(Image.open(path).convert("RGB")).astype(float)
    if a.shape[1] == 1152:
        a = unstar(a)
    rows, columns = grid
    high, wide = a.shape[0] // rows, a.shape[1] // columns
    first, last = inner or (dot * .22 + .5, 1 - dot * .22)
    for n in range(rows * columns):
        b = a[n // columns * high:(n // columns + 1) * high, n % columns * wide:(n % columns + 1) * wide]
        out = np.zeros((round(high / dot), round(wide / dot), 4), np.uint8)
        for y in range(out.shape[0]):
            for x in range(out.shape[1]):
                r, g, bl = np.median(b[int(y * dot + first):int((y + 1) * dot + last), int(x * dot + first):int((x + 1) * dot + last)].reshape(-1, 3), 0)
                if not (r > 150 and bl > 140 and g < min(r, bl) - 60):
                    out[y, x] = (r, g, bl, 255)
        yield out


def around(mask):
    return np.logical_or.reduce([np.roll(mask, s, (0, 1)) for s in ((0, 1), (1, 0), (0, -1), (-1, 0))])


def clean(c, reds=False):
    """Removes magenta rims and draws one closed dark line around the figure. reds: keep dark red inside, such as a book."""
    c = c.astype(int)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    pink = (c[..., 3] > 0) & (np.minimum(r, b) - g > 22) & ~((r > 110) & (b < r * .42))
    outside = c[..., 3] == 0
    if reds:
        pink &= around(around(outside)) | (b > r * .6)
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
    middle = np.median([np.ptp(x := np.argwhere(d[..., 3])[:, 1]) / 2 + x.min() if "whole" in look else np.argwhere(d[t:t + 3, :, 3])[:, 1].mean() for d, t in zip(drawings, tops)])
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


def poses(name):
    """Two rows of six poses, each with its middle in the middle of a cell and its lowest dot on the ground."""
    pictures = [next(steps(ROOT / "nb3" / name / "raw" / f"{kind}.png", GPT, grid=(1, 1))) for kind in ("poses", "more")]
    sheet = np.zeros((TALL * 2, WIDE * 6, 4), np.uint8)
    for n, middle in enumerate(sum(POSES[name], ())):
        whole, (row, column) = pictures[n // 6], divmod(n % 6, 3)
        # The upper three end well above the row below, where a sword or a light may reach up.
        cell = clean(np.pad(whole[row * 60:row * 60 + (60 if row else 56), PARTS[column]:PARTS[column + 1]], ((3, 3), (3, 3), (0, 0))), reds=True)
        down = n // 6 * TALL + FOOT - np.argwhere(cell[..., 3])[:, 0].max()
        right = n % 6 * WIDE + WIDE // 2 - middle - 3
        if n == 6:  # behind the log
            cell[FOOT - 9 - down % TALL:] = 0
        for y, x in np.argwhere(cell[..., 3]):
            sheet[y + down, x + right] = cell[y, x]
    drape(sheet, list(POSES).index(name))
    return finish(sheet)


def drape(sheet, n):
    """Clothes that hang over the seat and a leg on its far side, for whoever sits with their back to us. drape.png shows all four like that, two in a row."""
    whole = next(steps(ROOT / "nb3" / "drape.png", 1152 / 168, grid=(1, 1)))
    cell = clean(np.pad(whole, ((8, 8), (0, 0), (0, 0)))[n // 2 * 63:n // 2 * 63 + TALL, n % 2 * 84 + 6:n % 2 * 84 + 6 + WIDE])
    # The picture above the seat stays as it is.
    seat = FOOT - 11
    # Nothing hangs below the ground: what is too long loses rows right under the seat, not its hem.
    long = max(0, np.argwhere(cell[..., 3])[:, 0].max() - FOOT)
    sheet[TALL + seat:TALL * 2 - long, :WIDE] = cell[seat + long:]
    sheet[TALL * 2 - long:, :WIDE] = 0


def lounge(name):
    """One picture: sitting on a log, a hand beside the hip. lounge.png shows all four like that, two in a row."""
    n = list(POSES).index(name)
    whole = np.pad(next(steps(ROOT / "nb3" / "lounge.png", 1152 / 168, grid=(1, 1))), ((8, 8), (0, 0), (0, 0)))
    cell = clean(whole[n // 2 * 63 + 5:n // 2 * 63 + 5 + TALL, n % 2 * 84 + 6:n % 2 * 84 + 6 + WIDE])
    down = FOOT - np.argwhere(cell[..., 3])[:, 0].max()
    return finish(np.roll(cell, down, 0).astype(np.uint8))


def bed(name):
    """Twelve steps of going to sleep. The bedroll stays where the sleeping pose has it.

    bed.png has the main ones: yawning, kneeling, sitting, leaning back, lying, asleep. between.png has the one before each of them."""
    asleep = np.array(Image.open(ROOT / "characters" / f"{name}-poses.png").convert("RGBA"))[:TALL, :WIDE]
    corner = lambda dots: (dots[:, 0].max(), int(np.median(dots[dots[:, 0] == dots[:, 0].max()][:, 1])))
    low, middle = corner(np.argwhere(asleep[..., 3]))
    sheet = np.zeros((TALL, WIDE * 12, 4), np.uint8)
    for later, kind in enumerate(("between", "bed")):
        path = ROOT / "nb3" / name / "raw" / f"{kind}.png"
        whole = next(steps(path, Image.open(path).width / 160, grid=(1, 1)))
        for n in range(6):
            row, column = divmod(n, 3)
            cell = clean(np.pad(whole[row * 60:row * 60 + 60, PARTS[column]:PARTS[column + 1]], ((3, 3), (3, 3), (0, 0))), reds=True)
            dots = np.argwhere(cell[..., 3])
            foot, across = corner(dots)
            down, right = (FOOT - foot, WIDE // 2 - round(dots[:, 1].mean())) if n == 0 else (low - foot, middle - across)
            for y, x in dots:
                if 0 <= y + down < TALL and 0 <= x + right < WIDE:
                    sheet[y + down, (2 * n + later) * WIDE + x + right] = cell[y, x]
    return finish(sheet)


def moves(name):
    """Two rows of six steps with the feet on the ground, also in the jump: the page lifts it.

    First row, from moves.png: opening a bottle, drinking, wiping the mouth, about to jump, in the air, a fist raised. Second row,
    from falls.png: staggering, on the knees, lying, then the second step of eating, gathering and caring."""
    cut = lambda kind, row, column: np.array(Image.open(ROOT / "characters" / f"{name}-{kind}.png").convert("RGBA"))[row * TALL:row * TALL + TALL, column * WIDE:column * WIDE + WIDE].astype(int)
    standing, seconds = cut("turns", 1, 3), {9: cut("poses", 0, 2), 10: cut("poses", 1, 4), 11: cut("poses", 1, 3)}
    sheet = np.zeros((TALL * 2, WIDE * 6, 4), np.uint8)
    for later, kind in enumerate(("moves", "falls")):
        path = ROOT / "nb3" / name / "raw" / f"{kind}.png"
        whole = next(steps(path, Image.open(path).width / 160, grid=(1, 1)))
        for n in range(6):
            row, column = divmod(n, 3)
            drawn = clean(np.pad(whole[row * 60:row * 60 + 60, PARTS[column]:PARTS[column + 1]], ((3, 3), (3, 3), (0, 0))), reds=True)
            dots = np.argwhere(drawn[..., 3])
            down, step = FOOT - dots[:, 0].max(), later * 6 + n
            # The middle of the body for most. A second step goes where the first one is, dot on dot.
            right = WIDE // 2 - round(dots[:, 1].mean())
            if step < 6 or step in seconds:
                like = seconds.get(step, standing)
                def apart(right):
                    cell = put(drawn, dots, down, right)
                    # Whoever stands keeps the legs where they are. The arms may go anywhere.
                    top = 0 if step in seconds else FOOT - 16
                    return np.abs(cell[top:] - like[top:]).sum()
                right = min(range(right - 12, right + 13), key=apart)
            sheet[later * TALL:later * TALL + TALL, n * WIDE:n * WIDE + WIDE] = put(drawn, dots, down, right)
    return finish(sheet)


def roll(name):
    """Six steps of a dodge roll to the lower right: crouching, diving, a ball, upside down, one knee down, rising."""
    path = ROOT / "nb3" / name / "raw" / "roll.png"
    whole = next(steps(path, Image.open(path).width / 160, grid=(1, 1)))
    sheet = np.zeros((TALL, WIDE * 6, 4), np.uint8)
    for n in range(6):
        row, column = divmod(n, 3)
        drawn = clean(np.pad(whole[row * 60:row * 60 + 60, PARTS[column]:PARTS[column + 1]], ((3, 3), (3, 3), (0, 0))), reds=True)
        dots = np.argwhere(drawn[..., 3])
        sheet[:, n * WIDE:n * WIDE + WIDE] = put(drawn, dots, FOOT - dots[:, 0].max(), WIDE // 2 - round(dots[:, 1].mean()))
    return finish(sheet)


def put(drawn, dots, down, right):
    """An empty cell with a drawing in it, moved by so many dots."""
    cell = np.zeros((TALL, WIDE, 4), int)
    for y, x in dots:
        if 0 <= y + down < TALL and 0 <= x + right < WIDE:
            cell[y + down, x + right] = drawn[y, x]
    return cell


def slots(whole):
    """Cuts eight steps out of a picture. A sword may reach into the next part, so whatever hangs together stays together.

    Sparks and trails go to the figure they are nearest to."""
    solid, seen, pieces = whole[..., 3] > 0, np.zeros(whole.shape[:2], bool), []
    for start in map(tuple, np.argwhere(solid)):
        if seen[start]:
            continue
        seen[start], piece = True, [start]
        for y, x in piece:
            for near in ((y + j, x + i) for j in (-1, 0, 1) for i in (-1, 0, 1)):
                if 0 <= near[0] < solid.shape[0] and 0 <= near[1] < solid.shape[1] and solid[near] and not seen[near]:
                    seen[near] = True
                    piece.append(near)
        if len(piece) > 2:
            pieces.append(np.array(piece))
    pieces.sort(key=len, reverse=True)
    figures = sorted(pieces[:8], key=lambda piece: (piece[:, 0].mean() // (solid.shape[0] / 2), piece[:, 1].mean()))
    far = lambda piece, figure: np.abs(piece[:, None] - figure[None]).max(2).min()
    cells = [np.zeros_like(whole) for _ in figures]
    for piece in pieces:
        nearest = min(range(8), key=lambda n: far(piece, figures[n]))
        cells[nearest][tuple(piece.T)] = whole[tuple(piece.T)]
    return cells


def fight(name):
    """Two rows of eight steps, from the front and from behind. The foot at the back stays where it is, and of a wolf the tail."""
    sheet = np.zeros((TALL * 2, WIDE * 8, 4), np.uint8)
    for row, side in enumerate(("front", "back")):
        cells = slots(next(steps(ROOT / "nb3" / name / "raw" / f"fight_{side}.png", HEROES[name]["SE"]["dot"] if name == "wolf" else GPT, grid=(1, 1))))
        cells = [clean(np.pad(cell, ((3, 3), (3, 3), (0, 0))), reds=True) for cell in cells]
        spots = [np.argwhere(cell[..., 3]) for cell in cells]
        # A blade may point lower than the feet, so the ground is where most steps of a row of the picture end.
        ground = [int(np.median([s[:, 0].max() for s in spots[n // 4 * 4:n // 4 * 4 + 4]])) for n in range(8)]
        heel = [s[(s[:, 0] > g - 5) & (s[:, 0] <= g) | (name == "wolf")][:, 1].min() for s, g in zip(spots, ground)]
        first = spots[0]
        middle = int(np.median(first[:, 1] if name == "wolf" else first[first[:, 0] < first[:, 0].min() + 30][:, 1])) - heel[0]
        for n, cell in enumerate(cells):
            for y, x in spots[n]:
                j, i = y - ground[n] + FOOT, x - heel[n] - middle + WIDE // 2
                if 0 <= j < TALL and 0 <= i < WIDE:
                    sheet[row * TALL + j, n * WIDE + i] = cell[y, x]
    return finish(sheet)


def finish(sheet):
    """Brings a sheet down to 64 colors."""
    solid = sheet[..., 3] > 0
    palette = Image.fromarray(sheet[solid][None, :, :3]).quantize(64, method=Image.Quantize.MAXCOVERAGE, kmeans=2, dither=0)
    dots = np.array(Image.fromarray(sheet[..., :3]).quantize(palette=palette, dither=0).convert("RGB"))
    dots[~solid] = 0
    return Image.fromarray(np.dstack([dots, sheet[..., 3]]))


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
    if (seated := ROOT / "characters" / f"{name}-sit.png").exists():
        sit = np.array(Image.open(seated).convert("RGBA"))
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
    kind, make, names = {"poses": ("poses", poses, POSES), "lounge": ("lounge", lounge, POSES), "bed": ("bed", bed, POSES), "moves": ("moves", moves, POSES), "roll": ("roll", roll, POSES), "fight": ("fight", fight, HEROES)}.get(sys.argv[1], ("turns", build, HEROES)) if sys.argv[1:] else (None, None, ())
    if sys.argv[-1] not in names:
        sys.exit("Usage: python art/turns.py " + "|".join(HEROES) + "\n       python art/turns.py poses|lounge|bed|moves|roll " + "|".join(POSES) + "\n       python art/turns.py fight " + "|".join(HEROES))
    target = ROOT / "characters" / f"{sys.argv[-1]}-{kind}.png"
    make(sys.argv[-1]).save(target, optimize=True)
    print(target)
