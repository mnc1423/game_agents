"""The other places of the simulation as small stages, built like the camp. Needs Pillow and NumPy: python art/iso/places.py [NAME ...]

Writes NAME-day, NAME-night and NAME-depth to art/places. A person is about 20 tall in these measures.
"""
import math, os, sys
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
from camp import COLOURS, DAY, GROUND, EARTH, K, barrel, bush, chance, crate, details, log, noise, oak, pine, save_depth
from dots import Stage, ramp, turn
from light import FLAME, MOODS, lit, shine
from paint import dress, furnish

COLOURS = COLOURS | {k: ramp(v) for k, v in dict(
    plaster='#5a4038 #9a7a60 #c8a884 #e4ccA4 #f6e6c4', beam='#24161a #42282a #5c3a30 #7a5040 #98694c', floor='#3a2226 #6a4030 #8a563a #a86e48 #c68c5c',
    cobble='#3a3644 #6a6674 #8a8690 #a8a4a8 #c8c4c0', water='#1c3a5c #2c6088 #3f86ac #64b0cc #b4e4ec', purple='#2a1c44 #4a3270 #6c4c98 #9270bc #bc9cdc',
    hay='#5c4020 #9a7430 #c89c44 #e4c064 #f8e09c', glass='#28405c #4c7ca0 #7cb0cc #b0dce8 #e4f8fc', roof='#3c1c2c #6c2c38 #94423e #b85c48 #d87e5c').items()}


# ---- ground and walls

def land(s, side, top, seed=0):
    """A block of ground. top(x, y) names the surface and shifts its tone."""
    def look(q, w, n):
        x, y = w[..., 0], w[..., 1]
        up, layer = n[..., 2] > .5, w[..., 2] + 2 * noise(x + y, x - y, 6)
        colour, shift = top(x, y)
        pebble = noise(x + y * 1.7, w[..., 2] * 2.3, 3.2)
        return (np.where(up, colour, np.where(layer > -2.2, 'grass', 'earth')),
                np.where(up, shift, np.where(layer < -8, -.12, 0) + np.where(pebble > .8, .3, 0)))
    s.box((0, 0, -13), (side, side, 0), 'grass', GROUND, look=look)
    s.box((3, 3, -18), (side - 9, side - 9, -13), 'earth', EARTH)


def planks(x, y):
    row = np.floor(y / 5)
    seam = (np.abs(y / 5 % 1 - .5) > .43) | (np.abs((x + row * 17) / 31 % 1 - .5) > .485)
    return np.full(x.shape, 'floor', object), np.where(seam, -.45, (np.sin(row * 12.9) * .5) * .22)


def paving(x, y, size=7):
    row = np.floor(y / size)
    a, b = np.abs(y / size % 1 - .5), np.abs((x + (row % 2) * size / 2) / size % 1 - .5)
    tone = np.sin(row * 78.2 + np.floor((x + (row % 2) * size / 2) / size) * 37.7)
    return np.full(x.shape, 'cobble', object), np.where((a > .43) | (b > .43), -.42, tone * .14)


def room(s, side, tall, colour='plaster', base='beam'):
    """A wooden floor and the two walls at the back, open towards the viewer."""
    def bottom(q, w, n):
        c, d = planks(w[..., 0], w[..., 1])
        return np.where(n[..., 2] > .5, c, 'beam'), np.where(n[..., 2] > .5, d, np.where(w[..., 2] < -4, -.15, .1))
    s.box((0, 0, -7), (side, side, 0), 'floor', 3, look=bottom)
    def wall(axis):
        def look(q, w, n):
            along, z = w[..., axis], w[..., 2]
            post = np.abs(along / 23 % 1 - .5) > .44
            rail = (z > tall - 2.6) | (np.abs(z - 11) < 1.1)
            low = z < 10
            seam = np.abs(along / 4 % 1 - .5) > .42
            inside = n[..., 1 - axis] > .5
            return (np.where(~inside, 'beam', np.where(post | rail, 'beam', np.where(low, base, colour))),
                    np.where(~inside, 0, np.where(post | rail, .16, np.where(low, np.where(seam, -.3, 0), (noise(along, z, 5) - .5) * .05))))
        return look
    s.box((-3, -3, -7), (side, 0, tall), colour, 4, look=wall(0))
    s.box((-3, 0, -7), (0, side, tall), colour, 5, look=wall(1))


def window(s, axis, at, z, wide, tall, part):
    """In a back wall. axis 0: in the wall along x."""
    s.windows.append((1 - axis, at, z, wide, tall))
    def look(q, w, n):
        a, b = q[..., axis], q[..., 2]
        frame = (np.abs(a) > .8) | (np.abs(b) > .84) | (np.abs(a) < .1) | (np.abs(b) < .1)
        return np.where(frame, 'wood', 'glass'), np.where(frame, 0, (a + b > .4) * .3 - .05)
    a = (at, -.4, z) if axis == 0 else (-.4, at, z)
    b = (at + wide, .9, z + tall) if axis == 0 else (.9, at + wide, z + tall)
    s.box(a, b, 'glass', part, look=look)


# ---- things

def table(s, x, y, r, part, tall=8):
    s.post((x, y, 0), 1.3, tall - 1, 'bark', part)
    s.post((x, y, 0), 3.2, .9, 'bark', part)
    s.post((x, y, tall - 1.2), r, 1.4, 'wood', part, look=lambda q, w, n: ('wood', np.where(n[..., 2] > .9, np.where(np.abs(w[..., 0] / 3 % 1 - .5) > .42, -.25, .06), -.1)))


def stool(s, x, y, part, tall=4.8):
    s.post((x, y, 0), 2.0, tall - 1, 'bark', part)
    s.post((x, y, tall - 1), 3.0, 1.2, 'wood', part)


def mug(s, x, y, z, part):
    s.post((x, y, z), .9, 2, 'wood', part)
    s.ball((x, y, z + 2.1), (.9, .9, .5), 'canvas', part)


def bottle(s, x, y, z, colour, part, big=1.):
    s.post((x, y, z), .85 * big, 2.2 * big, colour, part)
    s.post((x, y, z + 2.2 * big), .38 * big, 1.3 * big, colour, part)


def lamp(s, x, y, z, part, cord=0):
    if cord:
        s.limb((x, y, z), (x, y, z + cord), .2, .2, 'dark', part, shadow=False)
    s.ball((x, y, z), (1.7, 1.7, 1.9), 'gold', part + 1, glow=True, shadow=False)
    s.post((x, y, z + 1.6), 2.1, .8, 'iron', part, shadow=False)


def shelf(s, axis, at, long, tall, depth, part, books=True, seed=0, off=0):
    """A shelf against a back wall or `off` before it, with books or bottles and jars."""
    rows = max(2, round(tall / 7.5))
    def look(q, w, n):
        along, z = w[..., axis] - at, w[..., 2]
        front = n[..., 1 - axis] > .5
        level = z / tall * rows
        row, high = np.floor(level), level % 1
        frame = (high < .13) | (high > .985) | (along < 1) | (along > long - 1) | (np.abs(along / 14 % 1 - .5) > .47)
        cell = np.floor(along / (1.35 if books else 3.4))
        pick = (np.sin(cell * 12.99 + row * 78.23 + seed) * 43758.5) % 1
        top = .55 + (.36 if books else .2) * ((pick * 7.3) % 1)
        colours = np.array(['red', 'blue', 'leaf', 'gold', 'purple', 'bark'], object)[np.minimum(5, (pick * 6).astype(int))]
        gap = (pick > .93) | (high > top) | (~np.full(pick.shape, books) & (np.abs(along / 3.4 % 1 - .5) > np.where(high > .52, .1, .3)))
        inner = np.where(gap, 'dark', colours)
        tone = np.where(gap, -.1, np.where(np.abs(high - top * .7) < .05, .35, 0) + np.where(np.abs(along / 1.35 % 1 - .5) > .38, -.2, 0) * books)
        return np.where(front & ~frame, inner, 'wood'), np.where(front & ~frame, tone, .04)
    a, b = ((at, off, 0), (at + long, off + depth, tall)) if axis == 0 else ((off, at, 0), (off + depth, at + long, tall))
    s.box(a, b, 'wood', part, look=look)


def rug(s, x0, y0, x1, y1, colour, part):
    def look(q, w, n):
        edge = np.maximum(np.abs(q[..., 0]), np.abs(q[..., 1]))
        diamond = (np.abs(q[..., 0]) + np.abs(q[..., 1])) % .5
        return np.where((edge > .92) | ((edge > .74) & (edge < .82)), 'gold', colour), np.where(diamond < .12, .25, 0)
    s.box((x0, y0, 0), (x1, y1, .5), colour, part, look=look)


def fence(s, a, b, part, tall=10):
    a, b = np.array(a, float), np.array(b, float)
    n = max(1, round(np.linalg.norm(b - a) / 13))
    for i in range(n + 1):
        x, y = a + (b - a) * i / n
        s.box((x - 1, y - 1, 0), (x + 1, y + 1, tall + 1.5 * chance(i, part)), 'wood', part)
    for z in (tall * .4, tall * .8):
        lo, hi = np.minimum(a, b) - .4, np.maximum(a, b) + .4
        s.box((*lo, z), (*hi, z + 1.6), 'wood', part + 1)


def lamppost(s, x, y, part):
    s.post((x, y, 0), 2.2, 2, 'iron', part)
    s.post((x, y, 0), .8, 25, 'iron', part)
    s.box((x - 1.7, y - 1.7, 25), (x + 1.7, y + 1.7, 29.5), 'gold', part + 1, glow=True, shadow=False)
    s.box((x - 2.3, y - 2.3, 29.5), (x + 2.3, y + 2.3, 30.8), 'iron', part, shadow=False)


def stall(s, x, y, long, colour, part, wares):
    """A counter under a striped roof, open towards y."""
    deep = 13
    for i in (0, long):
        for j in (0, deep):
            s.box((x + i - .7, y + j - .7, 0), (x + i + .7, y + j + .7, 25 - j * .35), 'wood', part)
    crate_look = lambda q, w, n: ('wood', np.where(n[..., 2] > .5, .1, np.where(np.abs(w[..., 0] / 4 % 1 - .5) > .42, -.35, -.05)))
    s.box((x, y + 5, 0), (x + long, y + deep, 8.5), 'wood', part + 1, look=crate_look)
    slope = np.array([0, deep + 7, -6.5]); slope = slope / np.linalg.norm(slope)
    axes = np.stack([[1, 0, 0], slope, np.cross([1, 0, 0], slope)], 1)
    s.add('box', (x + long / 2, y + deep / 2 + 1.5, 24), (long / 2 + 2, (deep + 7) / 2 + .6, .5), 'canvas', part + 2, axes=axes,
          look=lambda q, w, n: (np.where(np.floor((w[..., 0] - x) / 4.5) % 2 == 0, colour, 'canvas'), np.where(q[..., 1] > .9, -.15, 0)))
    wares(x, y + 5, 8.5)


# ---- the places

def inn(s, side):
    """The common room, and above the bar a gallery with the doors of the guest rooms"""
    up, deep, tall = 26, 18, 56
    room(s, side, tall)
    lights = [((12, 86, 8), 125, 2.1), ((66, 84, 29), 105, 1.9), ((88, 39.5, 15), 45, 1.3), *[((x, 6, 42), 42, .9) for x in (53, 85, 116)], *[((x - .5, y - .5, 13.5), 38, 1.3) for x, y in TABLES]]
    # the lower back wall with the gallery on top
    def lower(q, w, n):
        x, z = w[..., 0], w[..., 2]
        beam = (np.abs(x / 23 % 1 - .5) > .44) | (z > up - 3) | (np.abs(z - 11) < 1.1)
        top = n[..., 2] > .5
        c, d = planks(x, w[..., 1])
        return (np.where(top, c, np.where(beam | (z < 10), 'beam', 'plaster')),
                np.where(top, d + .08, np.where(beam, .16, np.where(z < 10, np.where(np.abs(x / 4 % 1 - .5) > .42, -.3, 0), (noise(x, z, 5) - .5) * .05))))
    s.box((0, 0, 0), (side, deep, up), 'plaster', 6, look=lower)
    door = lambda q, w, n: (np.where((np.abs(q[..., 0]) > .84) | (q[..., 2] > .9), 'beam', 'wood'), np.where(np.abs(w[..., 0] / 3 % 1 - .5) > .42, -.35, -.05))
    for i, x in enumerate((30, 62, 94)):
        s.box((x, 0, up), (x + 14, 1.4, up + 23), 'wood', 10, look=door)
        s.ball((x + 11, 1.9, up + 10), .8, 'gold', 11)
        s.box((x + 1, 1, up), (x + 13, 7, up + .5), ('red', 'blue', 'leaf')[i], 12)
    for x in (53, 85, 116):
        s.box((x - .8, 0, up + 13), (x + .8, 2, up + 14.5), 'iron', 13); s.ball((x, 2.4, up + 16), (1.2, 1.2, 1.8), 'gold', 14, glow=True, shadow=False)
    for x in np.linspace(21, side - 1, 14):
        s.box((x - .5, deep - 1.6, up), (x + .5, deep - .6, up + 8), 'wood', 15)
    s.box((20, deep - 2, up + 8), (side, deep, up + 9.6), 'wood', 16)
    # the stairs, wide enough for two, up to the gallery
    long, count = 48, 10
    tread = lambda q, w, n: (np.where((n[..., 2] > .5) & (np.abs(q[..., 0]) < .52), 'red', 'wood'), np.where(n[..., 2] > .5, .12, np.where(n[..., 0] > .5, np.where(np.abs(w[..., 1] / 4 % 1 - .5) > .42, -.4, -.12), -.2)))
    for i in range(count):
        s.box((0, deep + i * long / count, 0), (19, deep + (i + 1) * long / count, up - i * up / count), 'wood', 17 + i % 2, look=tread)
    for i in range(0, count + 1, 2):
        y, z = deep + i * long / count, up - i * up / count
        s.box((17.8, y - .7, z), (19.2, y + .7, z + 9), 'wood', 19)
    s.limb((18.5, deep, up + 9), (18.5, deep + long, 9), .9, .9, 'wood', 16)
    s.ball((18.5, deep + long, 10), 1.5, 'gold', 11)
    # the fireplace in the left wall
    stone = lambda q, w, n: ('stone', np.where((np.abs(w[..., 2] / 4 % 1 - .5) > .4) | (np.abs((w[..., 1] + np.floor(w[..., 2] / 4) * 2.7) / 6 % 1 - .5) > .44), -.3, 0))
    s.box((0, 73, 0), (9, 78, 18), 'stone', 20, look=stone); s.box((0, 94, 0), (9, 99, 18), 'stone', 20, look=stone)
    s.box((0, 72, 17), (10.5, 100, 21), 'wood', 21)
    s.box((0, 77, 21), (6, 95, tall), 'stone', 22, look=stone)
    s.box((0, 78, 0), (1.5, 94, 17), 'dark', 23)
    s.box((0, 78, 0), (10, 94, 1), 'stone', 23)
    log(s, (5, 80.5, 2.4), (5, 91.5, 2.4), 1.6, 24)
    for y, h in ((83, 2.6), (86.2, 3.6), (89.4, 2.4)):
        s.ball((5, y, 3 + h), (1.6, h * .7, h * 1.4), 'ember', 25, glow=True, shadow=False)
    for y, c in ((76, 'gold'), (82, 'red'), (96, 'blue')):
        bottle(s, 8, y, 21, c, 26, 1.1)
    # behind the bar below the gallery
    shelf(s, 0, 70, 42, 21, 4, 30, books=False, seed=3, off=deep)
    # the board with notices beside the stairs
    s.box((26, deep, 5), (48, deep + 1.4, 21), 'wood', 40)
    for i, (x, z, a, b) in enumerate(((28.5, 12, 6, 7), (36, 13.5, 5, 5.5), (42, 11, 4.4, 8), (36, 7, 5, 5), (29, 6.6, 5, 4))):
        s.box((x, deep + 1.4, z), (x + a, deep + 1.9, z + b), 'canvas', 41 + i % 2, look=lambda q, w, n: ('canvas', np.where(np.abs(w[..., 2] / 1.5 % 1 - .5) > .36, -.3, .1)))
    rug(s, 14, 74, 26, 98, 'red', 62)
    window(s, 1, 40, 32, 18, 15, 66); window(s, 1, 103, 28, 16, 15, 66)
    return lights

def bar(s, x, y, n):
    look = lambda q, w, n: (np.where(n[..., 2] > .5, 'wood', 'beam'), np.where(n[..., 2] > .5, .1, np.where(np.abs(w[..., 0] / 6 % 1 - .5) > .42, -.25, .12)))
    s.box((x, y, 0), (x + 48, y + 7, 10), 'wood', 31, look=look)
    for i, j in ((8, 3), (14, 4.5), (41, 3)):
        mug(s, x + i, y + j, 10, 32)
    s.post((x + 30, y + 3, 10), 3, .8, 'stone', 33); s.ball((x + 30, y + 3, 11.5), (2, 2, 1.2), 'hay', 34)
    s.post((x + 22, y + 2.5, 10), .6, 2.4, 'canvas', 60); s.ball((x + 22, y + 2.5, 13.3), (.6, .6, 1), 'gold', 61, glow=True, shadow=False)


def laid_table(s, x, y, n):
    """A round table with mugs, a plate and a candle"""
    table(s, x, y, 8.5, 50 + n)
    mug(s, x + 3, y - 3, 8.2, 58); mug(s, x - 3, y + 2, 8.2, 58)
    s.post((x + 2, y + 4, 8.2), 2, .5, 'stone', 59)
    s.post((x - .5, y - .5, 8.2), .5, 2, 'canvas', 60); s.ball((x - .5, y - .5, 11), (.5, .5, .9), 'gold', 61, glow=True, shadow=False)


# What stands in the common room: its drawing in art/painted/things, how it is built, where it stands.
TABLES = (46, 62), (92, 74), (56, 102), (100, 108)
INN = [('bar', bar, 66, 37), ('barrel', lambda s, x, y, n: barrel(s, x, y, 35), 58, 26), ('barrel', lambda s, x, y, n: barrel(s, x, y, 63), 9, 112),
       *[('stool', lambda s, x, y, n: stool(s, x, y, 36, 6), x, 50) for x in (76, 99)],
       *[(('table', 'table-bread')[i % 2], laid_table, x, y) for i, (x, y) in enumerate(TABLES)],
       # One at each table, where pages/places.js lets someone dine.
       *[('stool', lambda s, x, y, n: stool(s, x, y, 55 + n % 3, 6), x, y) for x, y in ((42.5, 50.5), (80, 72), (52.5, 90.5), (88.5, 103))],
       *[('stool', lambda s, x, y, n: stool(s, x, y, 68, 6), x, y) for x, y in ((24, 82), (31, 91), (25, 102), (37, 84))],
       ('lamp', lambda s, x, y, n: lamp(s, x, y, 34, 64, 10), 66, 84)]


def guestroom(s, side):
    room(s, side, 36)
    # the wardrobe
    s.box((56, 0, 0), (78, 9, 30), 'wood', 29, look=lambda q, w, n: (np.where((n[..., 1] > .5) & (np.abs(q[..., 0]) < .03), 'dark', 'wood'), np.where((n[..., 1] > .5) & (np.abs(np.maximum(np.abs(np.abs(q[..., 0]) - .5) * 2, np.abs(q[..., 2])) - .8) < .06), -.4, 0)))
    s.ball((65.4, 9.4, 14), .6, 'gold', 30); s.ball((68.6, 9.4, 14), .6, 'gold', 30)
    rug(s, 40, 38, 68, 62, 'red', 37)
    window(s, 0, 24, 15, 18, 15, 38); window(s, 1, 57, 15, 18, 15, 38)
    return [((7, 42, 14), 95, 2.0)]


def bed(s, x, y, n):
    """Its head is at the left wall."""
    s.box((x, y, 0), (x + 33, y + 22, 5), 'wood', 20); s.box((x + 1, y + 1, 5), (x + 32, y + 21, 7.5), 'canvas', 21); s.box((x + 12, y + .4, 5), (x + 32.6, y + 21.6, 8.4), 'blue', 22)
    s.box((x - 2, y, 0), (x + .4, y + 22, 14), 'wood', 20); s.ball((x + 6, y + 11, 8.6), (3.4, 6.5, 1.9), 'canvas', 23); s.box((x + 31.6, y, 0), (x + 33, y + 22, 8), 'wood', 20)


def nightstand(s, x, y, n):
    crate(s, x, y, 0, 8, 8, 24); s.post((x + 4, y + 4, 8), .6, 2.6, 'canvas', 25); s.ball((x + 4, y + 4, 11.4), (.6, .6, 1), 'gold', 26, glow=True, shadow=False)


def chest(s, x, y, n):
    s.box((x, y, 0), (x + 10, y + 16, 7), 'wood', 27, look=lambda q, w, n: (np.where(np.abs(np.abs(q[..., 1]) - .6) < .09, 'iron', 'wood'), 0)); s.box((x - .4, y - .4, 7), (x + 10.4, y + 16.4, 9.4), 'bark', 28)


def desk(s, x, y, n):
    s.box((x, y, 8), (x + 13, y + 20, 9.4), 'wood', 31)
    for i in (1, 10.4):
        for j in (1, 17.4):
            s.box((x + i, y + j, 0), (x + i + 1.6, y + j + 1.6, 8), 'wood', 32)
    s.box((x + 3, y + 4, 9.4), (x + 8, y + 10, 9.9), 'canvas', 33); s.post((x + 6, y + 15, 9.4), 1.3, 3, 'blue', 34); s.ball((x + 6, y + 15, 13.6), (1.6, 1.6, 1.4), 'red', 35)


GUESTROOM = [('bed', bed, 3, 12), ('nightstand', nightstand, 3, 38), ('chest', chest, 40, 15), ('desk', desk, 2, 56), ('stool', lambda s, x, y, n: stool(s, x, y, 36, 6), 21, 66)]


def market(s, side):
    def top(x, y):
        c, d = paving(x, y)
        wild = noise(x, y, 9) + .35 * noise(x + 40, y, 3) + np.maximum(0, np.maximum(8 - x, 8 - y)) * .05
        return np.where(wild > 1.0, 'grass', c), np.where(wild > 1.0, 0, d)
    land(s, side, top)
    # the shop: a house at the back with a door, a window and a sign
    def front(axis):
        def look(q, w, n):
            a, z = w[..., axis], w[..., 2]
            beam = (np.abs(a / 17 % 1 - .5) > .45) | (np.abs(z - 27) < 1.1) | (z > 41)
            return np.where(z < 5, 'stone', np.where(beam, 'beam', 'plaster')), (noise(a, z, 5) - .5) * .06
        return look
    def house(q, w, n):
        a, b = front(0)(q, w, n), front(1)(q, w, n)
        side_ = np.abs(n[..., 1]) > .5
        return np.where(side_, a[0], b[0]), np.where(side_, a[1], b[1])
    s.box((22, 6, 0), (74, 36, 43), 'plaster', 20, look=house)
    def gable(q, w, n):
        inside = 15.5 * (1 - (w[..., 2] - 43) / 16.5) - np.abs(w[..., 1] - 21)
        return np.where(inside < 0, None, np.where((inside < 2) | (np.abs(w[..., 1] - 21) < .9), 'beam', 'plaster')), 0
    tiles = lambda q, w, n: ('roof', np.where((np.abs(q[..., 1] * 5 % 1 - .5) > .38) | (np.abs((w[..., 0] + np.floor(q[..., 1] * 5) * 2) / 4 % 1 - .5) > .44), -.6, -.1))
    for way, middle, high, half in ((-1, 7.6, 53.4, 10.6), (1, 9.8, 51.5, 13.6)):
        d = np.array([0, way * 19., -17.]); d = d / np.linalg.norm(d)
        axes = np.stack([[1, 0, 0], d, np.cross([1, 0, 0], d) * way], 1)
        s.add('box', (48, 21 + way * middle, high), (27.4, half, .9), 'roof', 21 + (way > 0), axes=axes, look=tiles)
    s.box((74, 6, 43), (75, 36, 60), 'plaster', 23, look=gable)
    s.box((42, 35.5, 0), (53, 37, 22), 'wood', 24, look=lambda q, w, n: ('leaf', np.where(np.abs(w[..., 0] / 3.6 % 1 - .5) > .42, -.3, 0)))
    s.ball((51, 37.4, 11), .7, 'gold', 25)
    for x in (26, 58):
        s.box((x, 35.6, 10), (x + 12, 36.9, 22), 'glass', 26, look=lambda q, w, n: (np.where((np.abs(q[..., 0]) > .82) | (np.abs(q[..., 2]) > .84) | (np.abs(q[..., 0]) < .09), 'wood', 'glass'), (q[..., 0] + q[..., 2] > .3) * .25))
        s.box((x - 1, 36.6, 7), (x + 13, 39.4, 10), 'wood', 27)
        for i in range(5):
            s.ball((x + 1 + i * 2.6, 38, 11), 1.5, ('red', 'leaf', 'purple')[i % 3], 28)
    s.box((55.4, 36, 25), (56.6, 46, 26), 'iron', 29); s.box((55.6, 38, 18), (56.4, 45.5, 24.5), 'wood', 30, look=lambda q, w, n: (np.where(np.hypot(q[..., 1], q[..., 2]) < .5, 'red', 'wood'), 0))
    s.box((40, 37, 0), (55, 41, 1.4), 'stone', 31)
    n = 100
    for x, y, tall in ((9, 9, 48), (6, 40, 40)):
        oak(s, x, y, tall * .86, n); n += 10
    for x, y, r in ((84, 6, 5), (120, 8, 4), (6, 58, 4), (118, 118, 4), (60, 118, 4)):
        bush(s, x, y, r, n); n += 1
    return [((58, 60, 24), 75, 1.8), ((112, 58, 24), 75, 1.8), ((48, 44, 16), 45, .9)]


def food_stall(s, x, y, n):
    def wares(x, y, z):
        for i in range(4):
            c = ('red', 'leaf', 'gold', 'red')[i]
            s.box((x + 1 + i * 7, y + 1, z), (x + 7 + i * 7, y + 7, z + 1.6), 'wood', 40)
            for j in range(6):
                s.ball((x + 2.3 + i * 7 + (j % 3) * 1.7, y + 2.6 + (j // 3) * 2.6, z + 2.3), 1.15, c, 41 + i)
    stall(s, x, y, 30, 'red', 50, wares)


def cures_stall(s, x, y, n):
    def wares(x, y, z):
        for i in range(10):
            bottle(s, x + 2.5 + i * 2.5, y + 3 + (i % 2) * 2.4, z, ('red', 'purple', 'leaf', 'blue')[i % 4], 46 + i % 2, 1.15)
        for i in range(3):
            s.add('post', (x + 5 + i * 4, y + 6.6, z + 1), (1, 1, 1.5), 'canvas', 48, axes=np.stack([[0, 1, 0], [0, 0, 1], [1, 0, 0]], 1).astype(float))
    stall(s, x, y, 28, 'purple', 56, wares)


def well(s, x, y, n):
    ring = lambda q, w, n: ('stone', np.where((np.abs(w[..., 2] / 3.4 % 1 - .5) > .4) | (np.abs(np.arctan2(q[..., 1], q[..., 0]) * 2.2 % 1 - .5) > .42), -.28, 0))
    s.post((x, y, 0), 9, 8, 'stone', 64, look=ring); s.post((x, y, 7.6), 6.8, .7, 'water', 65)
    for i in (-1, 1):
        s.box((x - 1, y + i * 8.5 - .8, 0), (x + 1, y + i * 8.5 + .8, 22), 'wood', 66)
    s.box((x - 2, y - 10, 21), (x + 2, y + 10, 23), 'wood', 67); s.limb((x, y, 21), (x, y, 13), .25, .25, 'canvas', 68); s.post((x, y, 10), 1.8, 3, 'wood', 69)


def sacks(s, x, y, n):
    for i in range(3):
        s.ball((x + i * 5, y + (i % 2) * 4, 2.6), (3.4, 3, 3.2), 'canvas', 76 + i); s.ball((x + i * 5, y + (i % 2) * 4, 6), (1, 1, 1), 'hay', 76 + i)


def bench(s, x, y, n):
    s.box((x, y, 4), (x + 20, y + 5, 5.4), 'wood', 80)
    for i in (2, 16):
        s.box((x + i, y + .6, 0), (x + i + 2, y + 4.4, 4), 'wood', 81)


MARKET = [('stall-food', food_stall, 88, 14), ('stall-cures', cures_stall, 12, 62), ('well', well, 78, 78), *[('lamppost', lambda s, x, y, n: lamppost(s, x, y, 70), x, y) for x, y in ((58, 60), (112, 58))],
          ('crate', lambda s, x, y, n: crate(s, x, y, 0, 9, 8, 72), 109, 68), ('crate', lambda s, x, y, n: crate(s, x, y, 0, 9, 8, 74), 13, 89), ('barrel', lambda s, x, y, n: barrel(s, x, y, 73), 117, 83),
          ('barrel', lambda s, x, y, n: barrel(s, x, y, 75), 27, 92), ('sacks', sacks, 40, 100), ('bench', bench, 82, 108)]


def library(s, side):
    room(s, side, 42)
    shelf(s, 0, 4, 42, 34, 6, 20, seed=1); shelf(s, 0, 72, 38, 34, 6, 21, seed=5)
    shelf(s, 1, 8, 40, 34, 6, 22, seed=9); shelf(s, 1, 76, 34, 34, 6, 23, seed=13)
    window(s, 0, 49, 13, 20, 22, 24); window(s, 1, 52, 13, 20, 22, 24)
    # a ladder
    for y in (22, 28):
        s.limb((13, y, 0), (7, y, 33), .6, .6, 'wood', 25)
    for i in range(7):
        u = (i + 1) / 8
        s.limb((13 - 6 * u, 22, 33 * u), (13 - 6 * u, 28, 33 * u), .45, .45, 'wood', 25)
    rug(s, 40, 40, 90, 86, 'blue', 26)
    return [((70, 57, 17), 85, 1.8), ((27, 100, 27), 65, 1.3)]


def book(s, x, y, z, colour, part, open_=False):
    if open_:
        s.box((x, y, z), (x + 7, y + 5, z + .6), colour, part)
        s.box((x + .4, y + .4, z + .6), (x + 6.6, y + 4.6, z + 1.2), 'canvas', part + 1, look=lambda q, w, n: ('canvas', np.where((np.abs(q[..., 0]) < .07) | (np.abs(w[..., 1] / 1.1 % 1 - .5) > .38), -.3, .1)))
    else:
        s.box((x, y, z), (x + 5.4, y + 4, z + 1.5), colour, part, look=lambda q, w, n: (np.where((np.abs(n[..., 2]) < .5) & (np.abs(q[..., 2]) < .6) & (n[..., 1] > .5), 'canvas', colour), 0))


def long_table(s, x, y, n):
    """With a lamp, open books and a pile"""
    s.box((x, y, 7), (x + 34, y + 16, 8.4), 'wood', 30, look=lambda q, w, n: ('wood', np.where(np.abs(w[..., 1] / 4 % 1 - .5) > .44, -.25, .05)))
    for i in (2, 31):
        for j in (1.5, 13):
            s.box((x + i, y + j, 0), (x + i + 1.8, y + j + 1.8, 7), 'wood', 31)
    book(s, x + 4, y + 6, 8.4, 'red', 32, True); book(s, x + 22, y + 4, 8.4, 'leaf', 32, True)
    for i, c in enumerate(('blue', 'red', 'gold', 'purple')):
        book(s, x + 13 + (i % 2) * .7, y + 10 - (i % 2) * .5, 8.4 + i * 1.5, c, 34 + i)
    s.post((x + 22, y + 1.5, 8.4), 1.7, .8, 'gold', 38); s.post((x + 22, y + 1.5, 8.4), .5, 5, 'gold', 38); s.ball((x + 22, y + 1.5, 14), (1.7, 1.7, 2), 'gold', 39, glow=True, shadow=False)


def chair(s, x, y, back):
    s.box((x, y, 4), (x + 6, y + 6, 5), 'wood', 40)
    for i in (0, 5):
        for j in (0, 5):
            s.box((x + i, y + j, 0), (x + i + 1, y + j + 1, 4), 'wood', 40)
    s.box((x, y + back * 5, 5), (x + 6, y + back * 5 + 1, 13), 'red', 41)


def globe(s, x, y, n):
    s.post((x, y, 0), 2.6, 1, 'wood', 44); s.post((x, y, 0), .7, 7, 'wood', 44)
    s.ball((x, y, 11), 4.4, 'blue', 45, look=lambda q, w, n: (np.where(noise(q[..., 0] * 3 + 9, q[..., 2] * 3 + q[..., 1] * 2 + 5, 1.) > .56, 'leaf', 'blue'), 0))


def armchair(s, x, y, n):
    s.box((x, y + 2, 0), (x + 12, y + 14, 5.5), 'red', 46); s.box((x, y + 2, 0), (x + 3, y + 14, 14), 'red', 47); s.box((x, y, 0), (x + 12, y + 2.5, 8.5), 'red', 48); s.box((x, y + 13.5, 0), (x + 12, y + 16, 8.5), 'red', 48)


def pile(k):
    def books(s, x, y, n):
        for i in range(3 + k % 3):
            book(s, x + chance(i, k), y + chance(k, i), i * 1.5, ('leaf', 'red', 'blue', 'gold', 'purple')[(i + k) % 5], 50 + i)
    return books


LIBRARY = [('long-table', long_table, 48, 54), *[('chair-front', lambda s, x, y, n: chair(s, x, y, 1), x, 73) for x in (54, 70)], *[('chair-back', lambda s, x, y, n: chair(s, x, y, 0), x, 45) for x in (54, 70)],
           ('globe', globe, 100, 26), ('armchair', armchair, 12, 56), *[(f'books-{k + 1}', pile(k), x, y) for k, x, y in ((0, 24, 92), (1, 31, 96), (2, 104, 44), (0, 28, 14))],
           ('lamp', lambda s, x, y, n: lamp(s, x, y, 32, 58, 10), 27, 100), ('stool', lambda s, x, y, n: stool(s, x, y, 60, 6), 38, 92)]


def training(s, side):
    def top(x, y):
        ring = np.hypot(x - 66, y - 66) + (noise(x, y, 7) - .5) * 7
        line = np.abs(np.hypot(x - 66, y - 66) - 25) < .9
        way = (np.abs(y - 72 - 4 * np.sin(x / 15)) < 7 + noise(x, y, 5) * 3) & (x > 70)
        return np.where((ring < 42) | way, np.where(line, 'canvas', 'path'), 'grass'), np.where(line, -.25, (noise(x, y, 11) - .5) * .3)
    land(s, side, top)
    fence(s, (16, 13), (122, 13), 20); fence(s, (13, 16), (13, 122), 22)
    n = 100
    for kind, x, y, tall in (('pine', 6, 5, 56), ('oak', 24, 5, 40), ('pine', 48, 5, 46), ('pine', 66, 4, 52), ('oak', 88, 5, 38), ('pine', 110, 5, 46), ('pine', 5, 26, 48), ('oak', 6, 60, 38), ('pine', 5, 86, 48), ('pine', 5, 112, 42)):
        (pine if kind == 'pine' else oak)(s, x, y, tall * .86, n); n += 10
    for x, y, r in ((118, 118, 5), (108, 124, 4), (20, 124, 4), (124, 34, 4)):
        bush(s, x, y, r, n); n += 1
    s.ball((92, 118, 1), (4.4, 3.6, 3.4), 'stone', n)
    return [((112, 84, 24), 90, 2.0)]

def dummy(s, x, y, n, part=30):
    s.post((x, y, 0), 1.1, 11, 'wood', part)
    s.ball((x, y, 13), (4, 4, 5.4), 'hay', part + 1, look=lambda q, w, n: (np.where(np.abs(q[..., 2] - .1) < .14, 'red', 'hay'), (noise(w[..., 0] * 2, w[..., 2], 1.3) - .5) * .5))
    s.ball((x, y, 21), 2.9, 'canvas', part + 2)
    s.limb((x - 6, y + 6, 15), (x + 6, y - 6, 15), .9, .9, 'wood', part + 3)
    s.post((x, y, 0), 4, 1, 'bark', part)


def target(s, x, y, n, part=36):
    for i in (-4, 4):
        s.limb((x - 2, y + i, 0), (x + 1, y + i * .3, 19), .7, .7, 'wood', part)
    s.add('post', (x + 2, y, 13), (7, 7, 1.2), 'hay', part + 1, axes=np.stack([[0, 1, 0], [-.2, 0, .98], [.98, 0, .2]], 1),
          look=lambda q, w, n: ((lambda r: np.where(r < .2, 'gold', np.where(r < .48, 'red', np.where(r < .76, 'canvas', 'blue'))))(np.hypot(q[..., 0], q[..., 1])), 0))
    s.limb((x + 3, y + 1, 14), (x + 8, y + 1.6, 15), .25, .25, 'wood', part + 2)


def rack(s, x, y, n):
    """With swords and spears"""
    s.box((x, y, 0), (x + 2, y + 2, 14), 'wood', 40); s.box((x + 22, y, 0), (x + 24, y + 2, 14), 'wood', 40); s.box((x - 1, y, 11), (x + 25, y + 2, 13), 'wood', 41)
    for i in range(5):
        a = x + 4 + i * 4
        s.limb((a, y + 4, 1), (a, y + 1.6, 17 + (i % 2) * 5), .5, .4, 'iron' if i % 2 == 0 else 'wood', 42)
        s.box((a - 1.4, y + 2.6, 4.4), (a + 1.4, y + 4, 5.2), 'gold', 43) if i % 2 == 0 else s.ball((a, y + 1.4, 23), (.8, .8, 2), 'stone', 43)


def hay(s, x, y, n):
    for i, j, z in ((0, 0, 0), (9, 5, 0), (4, 2, 7)):
        s.box((x + i - 5, y + j - 3.5, z), (x + i + 5, y + j + 3.5, z + 7), 'hay', 46 + (z > 0), look=lambda q, w, n: (np.where(np.abs(np.abs(q[..., 0]) - .5) < .07, 'red', 'hay'), (noise(w[..., 0] * 1.5, w[..., 2] + w[..., 1], 1.2) - .5) * .5))


def water_barrel(s, x, y, n):
    barrel(s, x, y, 51); s.post((x, y, 12.4), 4.2, .4, 'water', 52)


TRAINING = [*[('dummy', dummy, x, y) for x, y in ((48, 32), (72, 28))], *[('target', target, 24, y) for y in (48, 74, 100)], ('rack', rack, 90, 21), ('hay', hay, 112, 50), ('water-barrel', water_barrel, 46, 121),
            ('long-log', lambda s, x, y, n: log(s, (x, y, 2.4), (x + 24, y, 2.4), 2.8, 50), 52, 108), ('lamppost', lambda s, x, y, n: lamppost(s, x, y, 70), 112, 84)]


def stream(x):
    return 96 + 9 * np.sin(x / 19) + 3 * np.sin(x / 7)


def brook(x, y):
    """The water, except for the stepping stones"""
    return (np.abs(y - stream(x)) < 7) & (np.abs(x - 82.5) > 3)


def forest(s, side):
    def top(x, y):
        off = y - stream(x)
        bank = (np.abs(off) < 9.5) & (np.abs(off) >= 7)
        way = np.abs(y - 58 - 7 * np.sin(x / 14)) + (noise(x + 50, y, 5) - .5) * 6 < 6
        colour = np.where(np.abs(off) < 7, 'water', np.where(bank, 'stone', np.where(way, 'path', 'grass')))
        ripple = noise(x * .6 + 30, y * 2.2, 2.4)
        return colour, np.where(np.abs(off) < 7, np.where(ripple > .78, .35, (np.abs(off) > 5.4) * .2 - .05), (noise(x, y, 9) - .5) * .32)
    land(s, side, top)
    n = 100
    for kind, x, y, tall in (('pine', 9, 8, 74), ('pine', 24, 6, 62), ('oak', 40, 9, 54), ('pine', 56, 5, 66), ('pine', 72, 9, 72), ('oak', 90, 8, 50), ('pine', 106, 6, 62), ('pine', 121, 10, 54),
                             ('pine', 7, 25, 64), ('oak', 9, 44, 52), ('pine', 6, 76, 60), ('pine', 14, 118, 46), ('oak', 40, 36, 44), ('pine', 86, 30, 50)):
        (pine if kind == 'pine' else oak)(s, x, y, tall * .86, n); n += 10
    n = 300
    for x, y, h in ((44, 80, 2.6), (47.5, 82, 1.8), (41, 78, 1.6), (96, 48, 2.4), (99, 50, 1.6), (30, 84, 2)):
        s.post((x, y, 0), .7, h, 'canvas', n)
        s.ball((x, y, h), (2, 2, 1.3), 'red', n + 1, look=lambda q, w, m: (np.where(q[..., 2] < -.1, None, np.where(noise(q[..., 0] * 3 + 9, q[..., 1] * 3 + 5, 1.) > .72, 'canvas', 'red')), .1))
    n += 2
    for i in range(4):
        x = 82 + (i % 2) * 1.5
        s.ball((x, stream(np.array(float(x))) - 6 + i * 4, .2), (2.2, 1.5, 1.2), 'stone', n)
    for x, y, r in ((36, 102, 4), (112, 108, 4.4), (118, 104, 3), (60, 116, 3)):
        s.ball((x, y, r * .3), (r * 1.2, r, r * .9), 'stone', n + 1)
    for i, (x, y) in enumerate(((54, 50), (20, 90), (80, 52), (118, 62), (92, 116), (50, 120), (28, 50), (110, 80), (70, 116))):
        for k in range(8):
            a = k * .8 + i
            s.limb((x, y, 0), (x + math.cos(a) * 4.4, y + math.sin(a) * 4.4, 4 + chance(i, k) * 2), .5, .25, 'leaf', n + 2 + k % 2, shadow=False)
    return []


def berries(s, x, y, n):
    bush(s, x, y, 6, 80)
    for i in range(9):
        a = i * 2.4
        s.ball((x + math.cos(a) * 5.4, y + math.sin(a) * 5.4 + 1.5, 6 * (.5 + .1 * (i % 6))), .8, 'red', 81, shadow=False)


def basket(s, x, y, n):
    """Full, on a tree stump"""
    s.post((x, y, 0), 4.6, 5, 'bark', 83, look=lambda q, w, m: (np.where(m[..., 2] > .9, 'wood', 'bark'), np.where((m[..., 2] > .9) & (np.abs(np.hypot(q[..., 0], q[..., 1]) - .5) < .15), -.2, 0)))
    s.post((x, y, 5), 3, 2.6, 'hay', 84); s.ball((x, y, 8), (2.6, 2.6, 1.3), 'red', 85)


FOREST = [*[('berries', berries, x, y) for x, y in ((64, 34), (26, 66), (108, 34), (72, 76))], ('hollow-log', lambda s, x, y, n: log(s, (x, y, 3), (x + 18, y + 6, 3), 3.5, 82), 46, 74), ('basket', basket, 94, 70), ('long-log', lambda s, x, y, n: log(s, (x, y, 2.4), (x + 24, y, 2.4), 2.8, 86), 100, 77)]


def deepforest(s, side):
    """No path anywhere: old trees close together, and one so old that it is hollow"""
    def top(x, y):
        bare = noise(x + 20, y + 70, 13) + (noise(x, y, 4) - .5) * .3 > .66
        den = np.hypot(x - 46, y - 46) + (noise(x, y, 6) - .5) * 6 < 13
        return np.where(den | bare, 'path', 'grass'), np.where(den | bare, -.12, -.16) + (noise(x, y, 8) - .5) * .4
    land(s, side, top)
    n = 100
    for x, y, tall in ((8, 7, 78), (28, 5, 88), (50, 6, 74), (68, 8, 84), (88, 5, 72), (107, 8, 78), (5, 28, 84), (7, 50, 72), (6, 70, 82), (8, 91, 68), (78, 24, 60), (112, 27, 54), (24, 74, 52)):
        pine(s, x, y, tall * .86, n); n += 10
    # the hollow tree: a thick trunk that runs out into roots, with a dark opening towards the clearing
    x, y = 34, 34
    def bark(q, w, m, x=x, y=y):
        a = np.arctan2(w[..., 1] - y, w[..., 0] - x)
        hole = (np.abs(a - math.pi / 4) < .52 - .0010 * w[..., 2] ** 2) & (w[..., 2] < 20)
        rim = (np.abs(a - math.pi / 4) < .68 - .0010 * w[..., 2] ** 2) & (w[..., 2] < 23)
        moss = noise(a * 9 + 40, w[..., 2], 5) > .66
        return np.where(hole, 'dark', np.where(moss & ~rim, 'leaf', 'bark')), np.where(hole, -.3, np.where(rim, .22, (np.sin(a * 17 + np.sin(w[..., 2] / 6)) > .5) * -.24))
    s.post((x, y, 0), 11, 24, 'bark', n, look=bark)
    s.limb((x, y, 22), (x + 1, y - 1, 50), 10.6, 7, 'bark', n, look=bark)
    for a, far in ((-.5, 21), (.1, 19), (1.5, 19), (2.1, 21), (3.0, 18), (4.4, 18)):
        s.limb((x + math.cos(a) * 8, y + math.sin(a) * 8, 6), (x + math.cos(a) * far, y + math.sin(a) * far, .4), 3.8, 1.2, 'bark', n)
    for i in range(24):
        u = i / 23
        a, out = i * 2.4, 21 * math.sqrt(max(0, 1 - (2 * u - .8) ** 2 * .8))
        s.ball((x + math.cos(a) * out, y + math.sin(a) * out, 46 + 27 * u), 7.6 + 3 * chance(i, x), 'leaf', n + 1 + i % 5,
               look=lambda q, w, m: (np.full(q.shape[:2], 'leaf', object), (noise(w[..., 0] - w[..., 1] + 90, w[..., 2] * 1.6 - w[..., 0], 1.9) - .5) * .8 - .22))
    n += 10
    # a giant that fell long ago
    log(s, (14, 108, 6.4), (58, 114, 6.4), 7, n)
    for i in range(7):
        s.ball((18 + i * 6, 108 + i * .8, 12.6), (4.6, 4, 1.8), 'leaf', n + 1)
    n += 2
    for x, y, r in ((97, 20, 6), (104, 24, 3.6), (110, 98, 5), (103, 104, 3), (70, 108, 3)):
        s.ball((x, y, r * .3), (r * 1.2, r, r * .9), 'stone', n)
        s.ball((x - .4, y - .4, r * .75), (r * .8, r * .7, r * .5), 'leaf', n + 1)
    n += 2
    for x, y, h in ((62, 105, 2.4), (65, 108, 1.6), (12, 100, 2.2), (92, 26, 2.4), (90, 28, 1.6), (112, 58, 2)):
        s.post((x, y, 0), .7, h, 'canvas', n)
        s.ball((x, y, h), (2, 2, 1.3), 'purple', n + 1, look=lambda q, w, m: (np.where(q[..., 2] < -.1, None, 'purple'), .1))
    n += 2
    for i, (x, y) in enumerate(((60, 24), (18, 58), (16, 96), (96, 40), (114, 44), (112, 76), (92, 112), (76, 114), (30, 92), (112, 112), (62, 16), (54, 94))):
        for k in range(10):
            a = k * .63 + i
            s.limb((x, y, 0), (x + math.cos(a) * 6, y + math.sin(a) * 6, 3 + chance(i, k) * 3), .7, .3, 'pine' if k % 3 else 'leaf', n + k % 2, shadow=False)
    return []


def fern_bed(s, x, y, n):
    """Branches and ferns laid down to sleep on"""
    for i in range(26):
        a, r = i * 2.4, 1.6 * math.sqrt(i)
        cx, cy = x + math.cos(a) * r * 1.2, y + math.sin(a) * r * .9
        s.limb((cx - 4, cy - 1.5 + chance(i, 2) * 3, .7 + chance(i, 3)), (cx + 4, cy + 1.5 - chance(i, 5) * 3, .9 + chance(i, 4)), .9, .5, ('leaf', 'pine', 'hay')[i % 3], 88 + i % 2)


def mushrooms(s, x, y, n):
    """Good ones to eat, on a rotten stump"""
    s.post((x, y, 0), 4.8, 6, 'bark', 90, look=lambda q, w, m: (np.where(m[..., 2] > .9, 'wood', 'bark'), 0))
    for i, (a, r, z, h, cap) in enumerate(((0, 0, 6, 3.6, 3), (1.2, 3.2, 6, 2.4, 2.2), (4, 3, 6, 2, 2), (.7, 6.6, 0, 3, 2.6), (2, 6.6, 0, 2, 2), (-.4, 6.6, 0, 2.2, 2.2))):
        cx, cy = x + math.cos(a) * r, y + math.sin(a) * r
        s.post((cx, cy, z), .9, h, 'canvas', 91)
        s.ball((cx, cy, z + h), (cap, cap, cap * .6), 'gold', 92, look=lambda q, w, m: (np.where(q[..., 2] < -.1, None, 'gold'), -.1))


DEEPFOREST = [('fern-bed', fern_bed, 50, 50), *[('mushrooms', mushrooms, x, y) for x, y in ((92, 60), (32, 88))], *[('berries', berries, x, y) for x, y in ((74, 40), (100, 86))],
              ('long-log', lambda s, x, y, n: log(s, (x, y, 2.4), (x + 24, y, 2.4), 2.8, 86), 58, 82)]


def raised(s, z, build, *args):
    """The same thing on higher ground"""
    before = len(s.shapes)
    build(s, *args)
    for shape in s.shapes[before:]:
        shape['at'] = shape['at'] + np.array([0, 0, z])


def tufts(s, places, n):
    for i, (x, y) in enumerate(places):
        for k in range(9):
            a = k * .7 + i
            s.limb((x, y, 0), (x + math.cos(a) * 5, y + math.sin(a) * 5, 4 + chance(i, k) * 3), .6, .25, 'leaf' if k % 3 else 'pine', n + k % 2, shadow=False)


def reeds(s, places, n):
    for i, (x, y) in enumerate(places):
        for k in range(7):
            a, r = k * 2.4 + i, 1.2 * math.sqrt(k)
            cx, cy, h = x + math.cos(a) * r, y + math.sin(a) * r, 8 + chance(i, k) * 6
            s.limb((cx, cy, 0), (cx + math.cos(a) * 1.4, cy, h), .5, .3, 'leaf', n, shadow=False)
            if k % 2:
                s.ball((cx + math.cos(a) * 1.4, cy, h), (.9, .9, 2), 'bark', n + 1, shadow=False)


def ripples(x, y, far):
    """How light the water is: far runs from 0 in the middle to 1 at the bank."""
    return np.where(noise(x * .6 + 30, y * 1.8, 2.6) > .78, .35, (far > .8) * .2 - .05)


FALL = 45, 67            # how far along the cliff the water falls


def outflow(y):
    return 50 + 7 * np.sin((y - 60) / 15)


def pool(x, y):
    """The pool under the waterfall and the stream that leaves it towards the lower left"""
    return pool_far(x, y) < 1


def pool_far(x, y):
    basin = np.hypot((x - 46) / 25, (y - 56) / 23)
    return np.where(y > 62, np.minimum(basin, np.abs(x - outflow(y)) / 9), basin)


def waterfall(s, side):
    def top(x, y):
        far = pool_far(x, y)
        bare = noise(x + 90, y + 10, 12) + (noise(x, y, 4) - .5) * .3 > .72
        colour = np.where(far < 1, 'water', np.where(far < 1.16, 'stone', np.where(bare, 'path', 'grass')))
        return colour, np.where(far < 1, ripples(x, y, far), (noise(x, y, 9) - .5) * .32)
    land(s, side, top)
    n = 100
    def rock(q, w, m):
        x, y, z = w[..., 0], w[..., 1], w[..., 2]
        flat = m[..., 2] > .5
        crack = np.abs((z + 3 * noise(x + y, x - y, 9)) / 9 % 1 - .5) > .43
        moss = noise(x + y * 1.3 + 7, z * 1.4, 6) > .72
        return np.where(flat, 'grass', np.where(moss, 'leaf', 'stone')), np.where(flat, (noise(x, y, 6) - .5) * .4, crack * -.3 + (noise(x + y * 1.6, z * 1.8, 3) - .5) * .4)
    # the cliff in pillars of different height, lower towards both ends
    for i, (a, b, deep, high) in enumerate(((0, 12, 17, 30), (12, 23, 24, 40), (23, 34, 20, 48), (34, 45, 27, 45), (45, 67, 20, 43), (67, 79, 28, 46), (79, 90, 21, 38), (90, 102, 25, 28), (102, 113, 18, 18), (113, 124, 13, 9))):
        s.box((0, a, 0), (deep, b, high), 'stone', n + i, look=rock)
    n += 10
    for i, (x, y, deep, high) in enumerate(((27, 30, 9, 15), (28, 68, 10, 13), (24, 84, 9, 10), (22, 14, 10, 17))):
        s.box((x - 4, y, 0), (x - 4 + deep, y + 11, high), 'stone', n + i, look=rock)
    n += 4
    # the river on top, the sheet of water, and foam where it lands
    s.box((0, FALL[0], 42), (21, FALL[1], 43.6), 'water', n)
    def sheet(q, w, m):
        y, z = w[..., 1], w[..., 2]
        streak = noise(y * 2.2, z * .16 + 40, 1.6)
        return np.where(streak > .74, 'glass', 'water'), np.where(streak > .74, .3, (streak - .3) * .8)
    s.box((18, FALL[0], 0), (23, FALL[1], 43.6), 'water', n + 1, look=sheet)
    for i in range(12):
        s.ball((25 + chance(i, 1) * 6, FALL[0] + 1 + i * 1.85, .6), (3 + chance(i, 2) * 2, 2.6, 2 + chance(i, 3) * 2), 'glass', n + 2, shadow=False)
    n += 3
    for x, y, r in ((40, 80, 4), (70, 40, 5), (73, 47, 3), (62, 82, 4), (34, 100, 4.6), (61, 104, 3), (48, 58, 3), (108, 112, 5), (102, 117, 3)):
        s.ball((x, y, r * .3), (r * 1.2, r, r * .9), 'stone', n)
    n += 1
    for x, y, tall, z in ((8, 7, 38, 30), (10, 29, 32, 48), (9, 84, 34, 38), (10, 97, 34, 28)):
        raised(s, z, pine, x, y, tall, n); n += 10
    for kind, x, y, tall in (('pine', 36, 6, 62), ('oak', 54, 7, 48), ('pine', 72, 5, 66), ('pine', 88, 8, 56), ('oak', 106, 7, 44), ('pine', 118, 22, 40), ('pine', 14, 118, 40)):
        (pine if kind == 'pine' else oak)(s, x, y, tall * .86, n); n += 10
    for x, y, r in ((84, 26, 5), (118, 104, 4), (24, 113, 4)):
        bush(s, x, y, r, n); n += 1
    tufts(s, ((76, 60), (70, 92), (98, 30), (114, 48), (88, 112), (66, 116), (74, 24), (112, 90)), n)
    return []


def river_far(x, y):
    return np.abs(y - 58 - 9 * np.sin(x / 23) - 2 * np.sin(x / 7)) / 18


def river_water(x, y):
    """The water, except for the ford"""
    return (river_far(x, y) < 1) & (np.abs(x - 92.5) > 3.6)


def river(s, side):
    def top(x, y):
        far = river_far(x, y)
        near = y > 60
        way = near & (np.abs(x - 93 - (y - 80) * .3) + (noise(x, y + 50, 5) - .5) * 6 < 6) & (y < 108) | (np.abs(y - 104 - 3 * np.sin(x / 11)) + (noise(x + 50, y, 5) - .5) * 6 < 6) & (x > 88)
        colour = np.where(far < 1, 'water', np.where(far < 1.3, 'stone', np.where(way, 'path', 'grass')))
        return colour, np.where(far < 1, ripples(x, y, far) - (far < .5) * .12, np.where((far >= 1) & (far < 1.3), .1 + (noise(x * 1.7, y * 1.7, 2) - .5) * .6, (noise(x, y, 9) - .5) * .32))
    land(s, side, top)
    n = 100
    for kind, x, y, tall in (('pine', 7, 6, 70), ('pine', 22, 9, 58), ('oak', 38, 6, 50), ('pine', 55, 8, 64), ('pine', 70, 5, 72), ('oak', 86, 10, 46), ('pine', 103, 6, 62), ('pine', 119, 9, 52),
                             ('pine', 7, 24, 54), ('oak', 11, 98, 46), ('pine', 8, 118, 50)):
        (pine if kind == 'pine' else oak)(s, x, y, tall * .86, n); n += 10
    # flat stones to walk over
    x = 92.5
    for i, y in enumerate(range(30, 80, 6)):
        if river_far(np.array(x), np.array(float(y))) < 1.1:
            s.ball((x + (i % 2) * 1.4 - .7, y, .2), (4, 2.8, 1.3), 'stone', n)
    for x, y, r in ((40, 62, 5), (46, 66, 3), (66, 46, 4), (112, 58, 4.4), (22, 70, 3.4), (70, 96, 4), (30, 116, 4.4), (120, 118, 4)):
        s.ball((x, y, r * .3), (r * 1.2, r, r * .9), 'stone', n + 1)
    n += 2
    reeds(s, ((52, 82), (58, 80), (14, 84), (20, 86), (112, 72), (118, 70), (32, 36), (120, 34), (76, 34)), n)
    n += 2
    # an old boat pulled up on the bank
    x, y = 36, 94
    def hull(q, w, m):
        board = np.abs(w[..., 2] / 2.2 % 1 - .5) > .4
        return np.where(q[..., 2] > .12, None, 'wood'), board * -.25 + (noise(w[..., 0], w[..., 2] * 3, 3) - .5) * .3
    s.ball((x, y, 5.6), (15, 6.6, 6), 'wood', n, look=hull)
    s.add('post', (x, y, 3.2), (12.4, 5, .5), 'bark', n + 1, axes=np.eye(3))
    for i in (-5, 4):
        s.box((x + i - 1.3, y - 5.6, 4.6), (x + i + 1.3, y + 5.6, 5.8), 'wood', n + 2)
    s.limb((x - 8, y + 7.5, .8), (x + 12, y + 10, .8), .6, .6, 'wood', n + 3)
    s.ball((x + 13, y + 10.2, .8), (3, 1.4, .8), 'wood', n + 3)
    n += 4
    for x, y, r in ((62, 122, 4), (120, 88, 4), (50, 20, 4)):
        bush(s, x, y, r, n); n += 1
    tufts(s, ((60, 98), (84, 118), (18, 108), (108, 116), (110, 92), (66, 24), (24, 30), (106, 26), (46, 112)), n)
    return []


def quarry_wall(x, y):
    """How far a place is from the two worked faces, along x = 0 and y = 0"""
    return np.minimum(x, y)


def quarry(s, side):
    """Stone was cut here in steps. What was not taken away still lies around."""
    def top(x, y):
        far = quarry_wall(x, y) + (noise(x, y, 9) - .5) * 12
        way = np.abs(y - 72 - 5 * np.sin(x / 17)) + (noise(x, y + 30, 5) - .5) * 6 < 7
        dust = (far < 52) | way & (x > 40)
        return np.where(dust, 'path', 'grass'), (noise(x, y, 7) - .5) * .34 - dust * .04
    land(s, side, top)
    n = 100
    def cut(q, w, m):
        x, y, z = w[..., 0], w[..., 1], w[..., 2]
        flat, along = m[..., 2] > .5, np.where(m[..., 0] > .5, y, x)
        row = np.floor(z / 8)
        joint = (np.abs(z / 8 % 1 - .5) > .44) | (np.abs((along + row * 7) / 17 % 1 - .5) > .47)
        turf = flat & (z > 39) | flat & (noise(x, y, 5) > .68)
        return np.where(turf, 'grass', 'stone'), np.where(flat, .12, joint * -.34 + np.sin(row * 9 + np.floor((along + row * 7) / 17) * 5) * .09)
    # steps along both backs, each row lower and further out, with bites taken out of them
    for a, b, deep, high in ((0, 30, 16, 48), (30, 62, 13, 44), (62, 90, 16, 34), (90, 112, 12, 20), (112, 126, 9, 9)):
        s.box((0, a, 0), (deep, b, high), 'stone', n, look=cut)
        if a:
            s.box((a, 0, 0), (b, deep, high + 3), 'stone', n + 1, look=cut)
        n += 2
    for a, b, deep, high in ((16, 46, 28, 24), (46, 74, 23, 16), (74, 96, 24, 8)):
        s.box((12, a, 0), (deep, b, high), 'stone', n, look=cut)
        n += 1
    for a, b, deep, high in ((28, 52, 25, 16), (52, 70, 30, 8)):
        s.box((a, 12, 0), (b, deep, high), 'stone', n, look=cut)
        n += 1
    # cut blocks, two of them stacked
    for x, y, z, a, b, c in ((44, 50, 0, 14, 9, 8), (46, 51, 8, 10, 7, 6), (34, 82, 0, 9, 13, 7), (98, 34, 0, 12, 8, 7)):
        s.box((x, y, z), (x + a, y + b, z + c), 'stone', n, look=cut)
        n += 1
    # a wooden crane with a block on its rope
    x, y = 80, 34
    s.post((x, y, 0), 4.6, 1.6, 'stone', n)
    s.limb((x, y, 0), (x, y, 44), 1.7, 1.4, 'beam', n + 1)
    s.limb((x - 9, y + 2, 29), (x + 20, y - 4, 49), 1.3, 1.1, 'wood', n + 1)
    s.limb((x, y, 42), (x + 20, y - 4, 49), .4, .4, 'canvas', n + 2)
    for a, b in ((-8, -7), (-7, 8), (8, 7)):
        s.limb((x + a, y + b, 0), (x, y, 18), 1.1, 1., 'wood', n + 1)
    s.limb((x + 19, y - 3.8, 19), (x + 19, y - 3.8, 48), .4, .4, 'canvas', n + 2, shadow=False)
    s.box((x + 14, y - 8, 12), (x + 24, y + 1, 19), 'stone', n + 3, look=cut)
    n += 4
    # a ladder against the lowest step, and tools left behind
    for dy in (0, 6):
        s.limb((32, 58 + dy, 0), (23, 58 + dy, 20), .8, .8, 'wood', n)
    for i in range(5):
        s.limb((31 - i * 1.8, 58, 3 + i * 3.8), (31 - i * 1.8, 64, 3 + i * 3.8), .6, .6, 'wood', n)
    s.limb((60, 56, 7), (54, 63, .8), .6, .6, 'wood', n + 1)
    s.limb((57, 54, 7), (63, 58, 7), .9, .5, 'iron', n + 2)
    n += 3
    for i in range(16):
        x, y = 102 + chance(i, 5) * 15, 10 + chance(i, 8) * 15
        s.ball((x, y, .8), (2 + chance(i, 1) * 3, 2 + chance(i, 2) * 2, 2 + chance(i, 3) * 2), 'stone', n)
    n += 1
    for x, y, r in ((30, 104, 4), (62, 116, 3.4), (116, 104, 4), (110, 48, 3)):
        s.ball((x, y, r * .3), (r * 1.2, r, r * .9), 'stone', n)
    n += 1
    for x, y, tall, z in ((7, 10, 40, 48), (7, 44, 34, 44), (42, 6, 38, 47), (8, 76, 34, 34), (76, 7, 32, 37)):
        raised(s, z, pine, x, y, tall, n); n += 10
    for x, y, r in ((18, 118, 5), (118, 30, 4), (100, 118, 4)):
        bush(s, x, y, r, n); n += 1
    tufts(s, ((60, 96), (40, 112), (112, 86), (92, 92), (116, 60), (74, 112), (104, 104)), n)
    return []


def mine(s, side):
    def top(x, y):
        dirt = (y < 81 - x * .22) | (abs(x - 54) < 10)
        return np.where(dirt, 'path', 'grass'), noise(x, y, 9) * .4 - .3
    land(s, side, top)
    for i, (a, b, depth, h) in enumerate(((0, 15, 22, 42), (15, 36, 29, 56), (36, 71, 24, 46),
                                         (71, 85, 31, 52), (85, 98, 22, 34), (98, 114, 14, 18))):
        s.box((a, 0, 0), (b, depth, h), 'stone', 100 + i)
        s.box((a, 0, h), (b, depth - 5, h + 6), 'stone', 110 + i)
    s.box((42, 24, 0), (66, 25, 27), 'dark', 120)
    for x in (38, 66):
        s.box((x, 24, 0), (x + 4, 30, 27), 'wood', 121)
    s.box((35, 23, 26), (73, 31, 31), 'wood', 122)
    for y in range(27, 103, 8):
        s.box((45, y, 0), (63, y + 3, .8), 'beam', 123)
    for x, end in ((48, 108), (60, 97)):
        s.box((x - 1, 25, .8), (x + 1, end, 2), 'iron', 124)
    s.add('box', (65, 104, 1), (1, 5, .7), 'iron', 125, axes=turn(25))
    for x in (47, 61):
        for y in (60, 72):
            s.add('post', (x, y, 5), (4, 4, 1.3), 'iron', 126, axes=turn(45))
    s.box((46, 56, 7), (62, 76, 9), 'beam', 127)
    for z in (9, 13):
        for x in (45, 61):
            s.box((x, 55, z), (x + 2, 77, z + 3.7), 'wood', 128)
        for y in (55, 75):
            s.box((47, y, z), (61, y + 2, z + 3.7), 'wood', 129)
    for x, y, z, r in ((82, 36, 4, 8), (93, 35, 3, 6), (86, 44, 3, 6), (85, 36, 10, 5), (98, 42, 2, 4)):
        s.ball((x, y, z), (r, r, r * .75), 'stone', 130)
    for x, y, angle in ((84, 57, 24), (89, 62, 6), (31, 59, -24)):
        s.add('box', (x, y, .7), (8, 1.6, .7), 'wood', 131, axes=turn(angle))
    s.post((33, 39, 0), 1.4, 23, 'bark', 132)
    for z, r, h, colour in ((19, 3, 1, 'iron'), (20, 2, 5, 'glass'), (25, 3, 1, 'iron')):
        s.post((33, 39, z), r, h, colour, 133)
    for x, y, dx in ((68, 38, 7), (72, 45, -5)):
        s.limb((x, y, 1), (x + dx, y + 2, 1), .8, .8, 'plaster', 134)
        for a, b in ((x, y), (x + dx, y + 2)):
            s.ball((a, b, 1), 1.5, 'plaster', 134)
    for x, y, h in ((12, 44, 36), (14, 78, 27), (110, 24, 32)):
        s.limb((x, y, 1), (x + 2, y, h), 3, .6, 'bark', 135)
        for d in (-1, 1):
            s.limb((x + 1, y, h * .5), (x + d * 9, y + 3, h * .8), 1.6, .5, 'bark', 135)
    return []


def ruins(s, side):
    def top(x, y):
        stone, tone = paving(x, y, 9)
        grass = (x > 107) | (y > 97) | ((tone < -.4) & (noise(x, y, 10) > .34))
        return np.where(grass, 'grass', stone), np.where(grass, 0, tone)
    land(s, side, top)
    for x, y, h in ((19, 18, 40), (54, 16, 35), (96, 16, 34), (16, 60, 32), (17, 97, 35)):
        oak(s, x, y, h, 100 + x)
    for i, h in enumerate((34, 28, 19, 12, 8, 15)):
        for z in range(0, h, 7):
            s.box((24, 29 + i * 11, z), (31, 40 + i * 11, z + 6.8), 'stone', 200 + i)
    for i, h in enumerate((39, 34, 27, 0, 0, 0, 29, 20, 9)):
        for z in range(0, h, 7):
            s.box((24 + i * 10, 23, z), (34 + i * 10, 30, z + 6.8), 'stone', 210 + i)
    for i in range(13):
        a = math.pi * i / 12
        s.add('box', (69 + 18 * math.cos(a), 26, 25 + 18 * math.sin(a)),
              (4, 4, 2.5), 'cobble', 225 + i, axes=turn(-45, 0, 15 * i))
    for x, y, h in ((32, 40, 29), (32, 52, 19), (40, 31, 31), (98, 31, 18)):
        for z in range(h, 4, -6):
            s.ball((x, y, z), (3, 3, 5), 'leaf', 240)
    for x, h in ((31, 31), (52, 19), (73, 8), (94, 25)):
        s.box((x - 6, 68, 0), (x + 6, 80, 3), 'stone', 241)
        for z in range(3, h, 6):
            s.post((x, 74, z), 4, 5.8, 'cobble', 242 + z)
    for i in range(4):
        s.add('post', (39 + i * 7, 90 + i, 4), (4, 4, 3.3), 'cobble', 280 + i, axes=turn(45, -82))
    s.box((46, 40, 0), (66, 59, 4), 'stone', 290)
    s.box((49, 43, 4), (62, 56, 13), 'cobble', 291)
    s.box((47, 41, 13), (65, 58, 16), 'stone', 292)
    s.limb((54, 58, 16), (58, 51, 16), .6, .5, 'dark', 293)
    tufts(s, [(40, 73), (83, 81), (109, 54), (23, 105)], 294)
    return []


def road(s, side):
    def top(x, y):
        d = abs(y - 60 - 8 * np.sin(x / 31))
        stone, tone = paving(x, y, 6)
        missing = noise(x // 7, y // 6, 1.5) > .73
        return np.where(d < 11, np.where(missing, 'path', stone), np.where(d < 13, 'path', 'grass')), np.where(d < 11, tone, noise(x, y, 8) * .35 - .2)
    land(s, side, top)
    oak(s, 30, 28, 61, 100)
    for i, (x, y, h) in enumerate(((61, 12, 42), (87, 17, 59), (109, 15, 46), (14, 98, 46))):
        pine(s, x, y, h, 110 + i * 10)
    for x, y in ((12, 43), (98, 26), (25, 112), (113, 34)):
        bush(s, x, y, 8, 150)
    for start, y, count in ((4, 82, 5), (84, 43, 4), (94, 76, 3)):
        for i in range(count):
            x = start + i * 9
            s.box((x, y, 0), (x + 8.8, y + 5, 4), 'stone', 160)
            if i:
                s.box((x - 4, y, 4), (x + 4, y + 5, 8), 'stone', 161)
    s.box((64, 80, 0), (71, 85, 12), 'cobble', 162)
    s.ball((67.5, 82.5, 12), (3.5, 2.5, 3), 'cobble', 162)
    s.post((101, 45, 0), 1.6, 31, 'bark', 163)
    s.box((88, 43, 24), (104, 46, 29), 'wood', 164)
    s.box((100, 43, 17), (114, 46, 22), 'wood', 165)
    def wheel(q, w, n):
        a, b = q[..., 0], q[..., 1]
        rim = np.hypot(a, b) > .76
        spoke = np.abs(np.sin(4 * np.arctan2(a, b))) < .29
        return np.where(rim, 'iron', np.where(spoke, 'wood', None)), 0
    for x in (48, 67):
        s.box((x, 29, 5), (x + 2, 51, 7), 'beam', 166)
        for y in (30, 50):
            if (x, y) != (67, 50):
                s.add('post', (x, y, 6), (6, 6, 1.5), 'wood', 167, axes=turn(-45, 90), look=wheel)
                s.add('post', (x, y, 6), (2, 2, 2), 'iron', 168, axes=turn(-45, 90))
    s.post((78, 53, 0), 6, 2, 'wood', 169, look=wheel)
    s.post((78, 53, 2), 2, 2, 'iron', 170)
    s.box((43, 31, 7), (74, 49, 9), 'wood', 171)
    for y in (31, 47):
        s.box((43, y, 9), (74, y + 2, 14), 'wood', 172)
        s.box((43, y, 15), (62, y + 2, 19), 'wood', 173)
    for x in (43, 72):
        s.box((x, 33, 9), (x + 2, 47, 18), 'beam', 174)
    tufts(s, [(15, 89), (55, 81), (89, 37), (111, 84), (42, 100)], 175)
    return []


def seat(at):
    return [('long-log', lambda s, x, y, n: log(s, (x, y, 2.4), (x + 24, y, 2.4), 2.8, 86), *at)]


PLACES = dict(inn=(inn, 124, 152), guestroom=(guestroom, 84, 106), market=(market, 124, 148), library=(library, 112, 122), training=(training, 130, 130), forest=(forest, 128, 172), deepforest=(deepforest, 120, 186), waterfall=(waterfall, 124, 184), river=(river, 128, 164), quarry=(quarry, 126, 204))
WATER = dict(forest=brook, waterfall=pool, river=river_water)
THINGS = dict(inn=INN, guestroom=GUESTROOM, market=MARKET, library=LIBRARY, training=TRAINING, forest=FOREST, deepforest=DEEPFOREST, waterfall=seat((82, 78)), river=seat((52, 104)), quarry=seat((56, 102)) + seat((87, 116)))
PLACES.update(mine=(mine, 126, 168), ruins=(ruins, 126, 88), road=(road, 126, 124))
THINGS.update(mine=seat((80, 98)), ruins=seat((74, 101)), road=seat((70, 99)))
INDOORS = ('inn', 'guestroom', 'library')


def floor(s, side, water=None):
    """Where nobody can walk: everything that stands between the shins and the shoulders of a person"""
    x, y = np.meshgrid(np.arange(side) + .5, np.arange(side) + .5, indexing='ij')
    taken = np.zeros((side, side), bool)
    # 7 and 8 are the heights of the table tops.
    for z in (2.5, 5, 7, 8, 9, 14):
        spots = np.stack([x, y, np.full(x.shape, z)], -1)
        for shape in s.shapes:
            if shape['shadow']:
                q = (spots - shape['at']) @ shape['axes'] / shape['size']
                flat = np.hypot(q[..., 0], q[..., 1])
                taken |= dict(box=np.abs(q).max(-1), ball=np.linalg.norm(q, axis=-1), post=np.maximum(flat, np.abs(q[..., 2])))[shape['kind']] < 1
    return taken | water(x, y) if water else taken


def scene(name, what):
    """what: 'all', 'room' for the place without its furniture, or the number of one piece of it by itself.

    Gives the picture by day, how near every dot is and its part. All: also the floor plan and the light by day and by night.
    side: how far the ground reaches. head: dots kept free above its back corner."""
    build, side, head = PLACES[name]
    wide = 2 * int(math.ceil(side * K) + 13)
    tall = int(head + side * K + 13 * 2.51 + 16)
    s = Stage(wide, tall, (wide // 2, head))
    lights = [] if type(what) is int else build(s, side)
    for n, (_, thing, x, y) in enumerate(THINGS.get(name, ())):
        if what in ('all', n):
            thing(s, x, y, n)
    plan = floor(s, side, WATER.get(name))
    for shape in s.shapes:
        shape['at'], shape['size'] = shape['at'] * K, shape['size'] * K
        if shape['look']:
            shape['look'] = lambda q, w, n, look=shape['look']: look(q, w / K, n)
    # The light is calculated by itself, so the picture that it falls on has no shadows on the ground yet.
    picture, near, part = s.draw(COLOURS, steps=(.20, .50, .90), floor_shadow=False, ring=what in ('all', 'room'), **DAY)
    if name not in INDOORS and type(what) is str:
        details(picture, part, seed=len(name))
    if what != 'all':
        return picture, near, part
    return picture, near, part, plan, *lit(s, [(tuple(v * K for v in at), reach * K, power, FLAME) for at, reach, power in lights], name in INDOORS,
                                           [(axis, *(v * K for v in place)) for axis, *place in s.windows])


def main(names):
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'places')
    jobs = [(name, what) for name in names for what in ['all', *(['room', *range(len(THINGS[name]))] if name in THINGS else [])]]
    with ProcessPoolExecutor(min(12, os.cpu_count())) as pool:
        drawn = dict(zip(jobs, pool.map(scene, *zip(*jobs))))
    for name in names:
        picture, near, part, plan, *light = drawn[name, 'all']
        ground = (3,) if name in INDOORS else (GROUND, EARTH)
        if name in THINGS:
            pieces = [(drawing, *drawn[name, n]) for n, (drawing, *_) in enumerate(THINGS[name])]
            picture, near = furnish(name, *drawn[name, 'room'], pieces, ground)
        else:
            picture = dress(name, picture, part, ground)
        for mood, shown in zip(MOODS, shine(picture, near, part, light)):
            Image.fromarray(shown).save(os.path.join(out, f'{name}-{mood}.png'), optimize=True)
        save_depth(near, os.path.join(out, f'{name}-depth.png'), plan)
        print(name, picture.shape)


if __name__ == '__main__':
    main([n for n in sys.argv[1:] if n in PLACES] or list(PLACES))
