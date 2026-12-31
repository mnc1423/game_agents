"""The campfire as a small stage seen at an angle. Needs Pillow and NumPy: python art/iso/camp.py

Writes camp-day, camp-night and camp-depth to art/places.
"""
import math, os
import numpy as np
from PIL import Image
from light import FLAME, MOODS, lit, shine
from paint import dress
from dots import Stage, ramp, turn

WIDE, TALL, MIDDLE = 600, 462, (300, 134)
K = 2.05                                     # the plan below is drawn smaller than it stands beside the heroes
SIDE = 140                                   # the ground reaches from 0 to here in x and y
FIRE = (74, 74)
GROUND, EARTH = 1, 2
COLOURS = {k: ramp(v) for k, v in dict(
    grass='#1e3a34 #2f5a3a #437a42 #5f9a4a #8cc061', path='#4a3030 #6e4a3c #8f6248 #b07d56 #d09c6a', earth='#2a1a24 #40282c #5a3830 #74493a #8a5a44',
    stone='#2e2a3c #4a465c #6c6880 #928ea4 #bcb8c8', bark='#2a1a20 #452c2a #64402f #85583c #a97850', wood='#3b2226 #6b4030 #93603e #bb8450 #dcae74',
    pine='#122a2e #1c4238 #2c6044 #43804c #6aa35a', leaf='#1c3428 #2f5a3a #4f8a4a #78ae54 #a8d070', canvas='#4a2c38 #9a6a60 #d0a884 #efdcb4 #fff6dc',
    red='#4a1a2c #86303c #b84a48 #dc7058 #f49c74', dark='#1a1220 #241828 #342234 #463044 #5a4054', blue='#1e2450 #30407c #4a62a8 #6c8cd0 #9cb8ec',
    iron='#16141e #26242e #3a3846 #5a5868 #8a8898', gold='#6e3c1c #b4702a #e8a83c #ffd76a #fff2b0', ember='#7a2418 #c84820 #ff7a28 #ffb040 #ffe088').items()}


def chance(*n):
    v = math.sin(sum(a * b for a, b in zip(n, (127.1, 311.7, 74.7)))) * 43758.5453
    return v - math.floor(v)


def noise(x, y, size):
    x, y = x / size, y / size
    i, j = np.floor(x), np.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    h = lambda a, b: (np.sin(a * 127.1 + b * 311.7) * 43758.5453) % 1
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def ground(q, w, n):
    x, y = w[..., 0], w[..., 1]
    far = np.hypot(x - FIRE[0], y - FIRE[1]) + (noise(x, y, 7) - .5) * 9
    way = np.abs(y - 78 - 6 * np.sin(x / 16)) + (noise(x + 50, y, 5) - .5) * 5      # the way out to the right
    bare = (far < 33) | ((way < 7) & (x > 74))
    top = n[..., 2] > .5
    layer = w[..., 2] + 2 * noise(x + y, x - y, 6)
    colour = np.where(top, np.where(bare, 'path', 'grass'), np.where(layer > -2.2, 'grass', 'earth'))
    pebble = noise(x + y * 1.7, w[..., 2] * 2.3, 3.2)
    shift = np.where(top, (noise(x, y, 11) - .5) * .30, np.where(layer < -8, -.12, 0) + np.where(pebble > .8, .3, 0))
    return colour, shift


def pine(s, x, y, tall, part):
    """eight tiers of branches with ragged ends, each darker below"""
    s.post((x, y, 0), 2.0, tall * .3, 'bark', part)
    for i in range(8):
        u = i / 7
        r, h, thick = tall * (.27 - .215 * u), tall * (.13 + .108 * i), tall * (.16 - .02 * u)
        def look(q, w, n, i=i):
            a = np.arctan2(q[..., 1], q[..., 0])
            rim = -.02 + .42 * np.abs(((a * 15 / (2 * math.pi) + i * .37 + chance(x, i)) % 1) - .5) * 2
            needle = noise(w[..., 0] - w[..., 1] + 200, w[..., 2] * .8, 1.1)
            return np.where(q[..., 2] < rim, None, 'pine'), .55 * (q[..., 2] - .62) + (needle - .5) * .34
        s.ball((x, y, h), (r, r, thick), 'pine', part + i + 1, look=look)


def bush(s, x, y, r, part, colour='leaf'):
    def look(q, w, n):
        return np.where(q[..., 2] < -.9, None, colour), (noise(w[..., 0] - w[..., 1] + 90, w[..., 2] * 1.6 - w[..., 0], 1.6) - .5) * .8
    for i in range(5):
        a = i * 1.26 + x
        s.ball((x + math.cos(a) * r * .55, y + math.sin(a) * r * .55, r * (.45 + .3 * chance(i, x))), r * .62, colour, part, look=look)


def oak(s, x, y, tall, part):
    s.limb((x, y, 0), (x + 1, y, tall * .55), 3.4, 2.4, 'bark', part)
    def look(q, w, n):
        return np.full(q.shape[:2], 'leaf', object), (noise(w[..., 0] - w[..., 1] + 90, w[..., 2] * 1.6 - w[..., 0], 1.9) - .5) * .8
    for i in range(17):
        u = i / 16
        a, out = i * 2.4 + x, tall * .30 * math.sqrt(max(0, 1 - (2 * u - .9) ** 2 * .8))
        s.ball((x + math.cos(a) * out, y + math.sin(a) * out, tall * (.50 + .42 * u)), tall * (.135 + .04 * chance(i, x)), 'leaf', part + 1 + i % 5, look=look)


def log(s, a, b, r, part):
    a, b = np.array(a, float), np.array(b, float)
    long = (b - a) / np.linalg.norm(b - a)
    side = np.cross(long, [0, 0, 1.])
    axes = np.stack([side, np.cross(long, side), long], 1)
    def look(q, w, n):
        end = np.abs(q[..., 2]) > .999
        ring = np.hypot(q[..., 0], q[..., 1])
        return np.where(end, 'wood', 'bark'), np.where(end, np.where((ring > .45) & (ring < .7), -.15, .25), (np.sin(np.arctan2(q[..., 0], q[..., 1]) * 7) > .55) * -.2)
    s.add('post', (a + b) / 2, (r, r, np.linalg.norm(b - a) / 2), 'bark', part, axes=axes, look=look)


def tent(s, x0, x1, y, half, tall, part):
    """an A-frame with the open side to the lower right"""
    for side in (-1, 1):
        a, b = np.array([0, y, tall]), np.array([0, y + side * half, 0.])
        long = (a - b) / np.linalg.norm(a - b)
        axes = np.stack([[1, 0, 0], np.cross(long, [1, 0, 0]), long], 1)
        def look(q, w, n):
            stripe = np.floor((w[..., 0] - x0) / 6.5) % 2 == 0
            return np.where((q[..., 2] < -.90) | stripe, 'red', 'canvas'), np.where(np.abs(q[..., 0]) > .94, -.12, 0) + .08 * q[..., 2]
        s.add('box', ((x0 + x1) / 2, *((a + b) / 2)[1:]), ((x1 - x0) / 2, .7, np.linalg.norm(a - b) / 2 + .8), 'canvas', part + (side > 0), axes=axes, look=look)
    s.box((x0 + 1, y - half + 3, 0), (x1 - 2, y + half - 3, .6), 'dark', part + 2)
    back = lambda q, w, n: (np.where(np.abs(w[..., 1] - y) > half * (1 - w[..., 2] / tall), None, 'dark'), 0)
    s.box((x0, y - half, 0), (x0 + 1, y + half, tall), 'dark', part + 2, look=back)
    for side in (-1, 1):                     # the two flaps, folded aside
        def flap(q, w, n, side=side):
            d = (w[..., 1] - y) * side
            edge = half * (1 - w[..., 2] / tall)
            return np.where((d < edge - 4.6 - w[..., 2] * .05) | (d > edge) | (d < 0), None, 'canvas'), -.05
        s.box((x1 - 1, y - half, 0), (x1, y + half, tall), 'canvas', part + 3, look=flap)
    s.box((x0 + 10, y - 5, .6), (x1 - 3, y + 4, 2.6), 'blue', part + 4)
    s.ball((x0 + 11, y, 3.6), (3, 4.5, 1.8), 'canvas', part + 5)
    for x in (x0, x1):
        s.limb((x, y, tall - 1), (x, y, tall + 3), .7, .7, 'wood', part + 6)


def crate(s, x, y, z, a, tall, part):
    def look(q, w, n):
        side = np.sort(np.abs(q), -1)
        frame = side[..., 1] > .74
        seam = np.abs(((w[..., 2] - z) / tall * 4) % 1 - .5) > .42
        return np.full(q.shape[:2], 'wood', object), np.where(frame, .12, np.where(seam & (n[..., 2] < .5), -.42, -.14))
    s.box((x, y, z), (x + a, y + a, z + tall), 'wood', part, look=look)


def barrel(s, x, y, part):
    def look(q, w, n):
        band = (np.abs(np.abs(q[..., 2]) - .55) < .13) & (np.abs(n[..., 2]) < .6)
        top = n[..., 2] > .9
        stave = np.sin(np.arctan2(q[..., 1], q[..., 0]) * 9) > .8
        return np.where(band, 'iron', 'wood'), np.where(top, np.where(np.hypot(q[..., 0], q[..., 1]) > .8, .1, -.25), np.where(stave, -.22, 0))
    s.post((x, y, 0), 5.2, 12.5, 'wood', part, look=look)


def build():
    s = Stage(WIDE, TALL, MIDDLE)
    # the block of ground, broken at the front like a piece cut out of the world
    s.box((0, 0, -13), (SIDE, SIDE, 0), 'grass', GROUND, look=ground)
    s.box((3, 3, -18), (SIDE - 9, SIDE - 9, -13), 'earth', EARTH)
    # wood behind the camp, along the two far edges
    n = 100
    for kind, x, y, tall in (('pine', 11, 9, 64), ('pine', 24, 5, 49), ('pine', 6, 21, 52), ('pine', 38, 8, 55), ('oak', 57, 9, 47), ('pine', 71, 5, 42), ('pine', 82, 8, 57), ('pine', 95, 5, 48), ('pine', 106, 11, 45),
                             ('pine', 118, 5, 40), ('oak', 128, 12, 42), ('pine', 9, 35, 55), ('pine', 5, 49, 44), ('pine', 6, 72, 46), ('oak', 10, 94, 36), ('pine', 8, 114, 52), ('pine', 20, 129, 38), ('pine', 6, 130, 44)):
        (pine if kind == 'pine' else oak)(s, x, y, tall * .86, n)
        n += 10
    for x, y, r in ((22, 22, 6), (47, 16, 5), (71, 16, 5), (92, 17, 5), (114, 22, 5), (131, 27, 4), (13, 76, 4), (20, 110, 5), (131, 126, 5), (119, 133, 4), (44, 133, 4)):
        bush(s, x, y, r, n)
        n += 1
    tent(s, 14, 46, 50, 15.5, 27, 300)
    # stores beside the tent
    crate(s, 62, 20, 0, 12, 10, 320)
    crate(s, 63.5, 21, 10, 9, 8, 321)
    crate(s, 82, 21, 0, 9, 8, 322)
    barrel(s, 102, 28, 323)
    s.ball((87, 25.5, 9.4), (3.4, 3.4, 1.8), 'red', 324)                 # apples
    s.ball((85, 26, 10), 1.6, 'red', 325); s.ball((89, 24, 10.2), 1.6, 'red', 325); s.ball((88, 28, 10), 1.6, 'leaf', 326)
    # sword rack: two posts, a bar, a shield leaning on it
    for y in (89, 101):
        s.box((14, y, 0), (16, y + 2, 15), 'wood', 330)
    s.box((14, 87, 12), (16, 105, 14), 'wood', 330)
    turned = turn(100)
    s.add('post', (18.5, 96, 7.5), (6, 6, .8), 'blue', 331, axes=np.stack([[0, 1, 0], [-.25, 0, .97], [.97, 0, .25]], 1),
          look=lambda q, w, n: (np.where(np.hypot(q[..., 0], q[..., 1]) > .78, 'gold', np.where(np.hypot(q[..., 0], q[..., 1]) < .25, 'gold', 'blue')), 0))
    # the fire: ring of stones, crossed logs, a pot on three legs
    for i in range(11):
        a = i / 11 * 2 * math.pi
        s.ball((FIRE[0] + math.cos(a) * 9.4, FIRE[1] + math.sin(a) * 9.4, .8), (2.3 + .5 * chance(i), 2.3, 2.1), 'stone', 340 + i % 2)
    s.post((*FIRE, -.4), 7.4, .8, 'ember', 345, look=lambda q, w, n: (np.where(noise(w[..., 0], w[..., 1], 2.2) > .55, 'ember', 'dark'), 0))
    for i in range(4):
        a = i * math.pi / 2 + .5
        s.limb((FIRE[0] + math.cos(a) * 7, FIRE[1] + math.sin(a) * 7, 1.2), (FIRE[0], FIRE[1], 5), 1.5, 1.2, 'bark', 346 + i, shadow=False)
    # four logs to sit on
    f = FIRE
    log(s, (44, 86, 2.4), (44, 98.5, 2.4), 2.8, 350)
    log(s, (f[0] - 9, f[1] - 30, 2.4), (f[0] + 9, f[1] - 30, 2.4), 2.8, 351)
    log(s, (f[0] + 30, f[1] - 9, 2.4), (f[0] + 30, f[1] + 9, 2.4), 2.8, 352)
    log(s, (f[0] - 9, f[1] + 30, 2.4), (f[0] + 9, f[1] + 30, 2.4), 2.8, 353)
    # firewood and an axe in a stump at the front left
    for i, (y, z) in enumerate(((0, 2.4), (4.8, 2.4), (9.6, 2.4), (2.4, 6.4), (7.2, 6.4), (4.8, 10.4))):
        log(s, (32, 113 + y, z), (46, 113 + y, z), 2.4, 360 + i)
    s.post((72, 125, 0), 4.6, 6, 'bark', 370, look=lambda q, w, n: (np.where(n[..., 2] > .9, 'wood', 'bark'), np.where((n[..., 2] > .9) & (np.abs(np.hypot(q[..., 0], q[..., 1]) - .5) < .15), -.2, 0)))
    s.limb((72, 125, 7), (79, 122, 15), .7, .7, 'wood', 371)
    s.box((70.5, 123.6, 5.5), (73.5, 126.4, 9.5), 'iron', 372)
    # signpost at the way out, with a lantern
    s.box((126, 56, 0), (128, 58, 24), 'wood', 380)
    s.box((127, 50, 16), (128.6, 65, 21), 'wood', 381)
    s.limb((127, 57, 23.5), (129, 51, 24.5), .7, .7, 'iron', 382)
    s.box((128.4, 48.8, 18), (131.2, 51.6, 22.5), 'gold', 383, glow=True, shadow=False)
    s.box((128, 48.4, 22.5), (131.6, 52, 23.5), 'iron', 384, shadow=False)
    # a pot over the fire on three legs
    top = (f[0], f[1], 25)
    for a in (.4, 2.5, 4.6):
        s.limb((f[0] + math.cos(a) * 11, f[1] + math.sin(a) * 11, 0), top, .55, .5, 'bark', 400, shadow=False)
    s.limb(top, (f[0], f[1], 19), .3, .3, 'iron', 401, shadow=False)
    s.ball((f[0], f[1], 16.4), (4.2, 4.2, 3.6), 'iron', 402, look=lambda q, w, n: (np.where(q[..., 2] > .62, None, 'iron'), np.where(q[..., 2] > .42, .3, 0)), shadow=False)
    s.post((f[0], f[1], 17.6), 3.3, .5, 'gold', 403, shadow=False)
    # ropes and pegs of the tent
    for y0, y1 in ((34.5, 28), (65.5, 72)):
        for x in (18, 42):
            s.limb((x, y0 + (4 if y0 < 50 else -4), 8), (x, y1, .3), .22, .22, 'canvas', 404)
            s.limb((x, y1, 0), (x, y1 + (.6 if y1 > 50 else -.6), 2), .45, .45, 'wood', 405)
    # a string of small lamps from the tent to the trees
    a, b = np.array([46., 50, 29]), np.array([105., 14, 30])
    for i in range(41):
        u = i / 40
        q = a + (b - a) * u - np.array([0, 0, 22 * u * (1 - u)])
        if i < 40:
            v = (i + 1) / 40
            s.limb(q, a + (b - a) * v - np.array([0, 0, 22 * v * (1 - v)]), .22, .22, 'dark', 406, shadow=False)
        if i % 5 == 3:
            s.ball(q - [0, 0, 1.3], .75, 'gold', 407, glow=True, shadow=False)
    # a rolled blanket, a bucket, a book left on a log
    log(s, (56, 112, 1.8), (56, 120, 1.8), 1.8, 408)
    s.post((97, 42, 0), 2.8, 4.4, 'iron', 409, look=lambda q, w, n: (np.where(n[..., 2] > .9, np.where(np.hypot(q[..., 0], q[..., 1]) < .75, 'blue', 'iron'), 'iron'), .1))
    s.box((f[0] - 6, f[1] + 28.6, 6.1), (f[0] - 3, f[1] + 31.2, 7), 'red', 410)
    # stepping stones on the way out
    for i in range(7):
        x = 110 + i * 4.2
        y = 78 + 6 * math.sin(x / 16) + (1.8 if i % 2 else -1.8)
        s.ball((x, y, -.1), (1.8 + .5 * chance(i, 3), 1.6, .55), 'stone', 411)
    # ferns and toadstools
    for i, (x, y) in enumerate(((14, 82), (32, 80), (90, 118), (126, 94), (113, 40), (58, 131), (133, 40), (90, 134), (56, 26), (28, 104))):
        for k in range(7):
            a = k * .9 + i
            s.limb((x, y, 0), (x + math.cos(a) * 3.6, y + math.sin(a) * 3.6, 3.4 + chance(i, k) * 1.6), .5, .25, 'leaf', 412 + k % 2, shadow=False)
    for x, y, h in ((24, 84, 2.2), (26, 86, 1.5), (117, 122, 2.4), (119.5, 121, 1.6), (82, 129, 1.8)):
        s.post((x, y, 0), .55, h, 'canvas', 414)
        s.ball((x, y, h), (1.7, 1.7, 1.1), 'red', 415, look=lambda q, w, n: (np.where(q[..., 2] < -.1, None, np.where(noise(q[..., 0] * 3 + 9, q[..., 1] * 3 + 5, 1.) > .72, 'canvas', 'red')), .1))
    # stones
    for x, y, r in ((102, 126, 4), (107, 123, 2.6), (30, 76, 2.4), (134, 106, 2.6), (76, 38, 1.8)):
        s.ball((x, y, r * .3), (r * 1.2, r, r * .9), 'stone', 390 + int(r * 10))
    for shape in s.shapes:
        shape['at'], shape['size'] = shape['at'] * K, shape['size'] * K
        if shape['look']:
            shape['look'] = lambda q, w, n, look=shape['look']: look(q, w / K, n)
    return s


DAY = dict(tint=np.array([1., 1., 1.]), base=.20, sun=.70)


def details(picture, part, seed=3):
    """grass blades, flowers and mushrooms, dot by dot, in the light that lies there"""
    rng = np.random.default_rng(seed)
    tall, wide = part.shape
    grass = lambda x, y: part[y, x] == GROUND and picture[y, x, 1] > picture[y, x, 0] * 1.02
    for _ in range(10000):
        x, y = int(rng.integers(3, wide - 3)), int(rng.integers(4, tall - 4))
        if not all(grass(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
            continue
        here = picture[y, x, :3].astype(float)
        kind = rng.random()
        if kind < .55:
            picture[y - 1:y + 1, x, :3] = np.clip(here * 1.22, 0, 255)
            picture[y, x + 1, :3] = here * .80
        elif kind < .92:
            picture[y, x, :3] = here * .78
            picture[y - 1, x - 1, :3] = picture[y - 1, x + 1, :3] = np.clip(here * 1.15, 0, 255)
        else:
            bright = np.array([[255, 236, 170], [240, 150, 170], [190, 200, 255]][int(rng.integers(3))], float)
            picture[y - 1, x, :3] = np.clip(bright * (here.max() / 150 + .25), 0, 255)
            picture[y, x, :3] = here * .8


# The fire, the lantern at the signpost and the string of small lamps: place, reach, strength
LIGHTS = [((*FIRE, 11), 105, 2.3), ((127, 47, 19), 45, 1.3), *[((46 + 59 * u, 50 - 36 * u, 28 + u - 22 * u * (1 - u)), 26, .45) for u in (.2, .45, .7, .95)]]


def scene():
    """The camp in even daylight, how near every dot is, its part, and the light by day and by night"""
    s = build()
    picture, near, part = s.draw(COLOURS, steps=(.20, .50, .90), floor_shadow=False, **DAY)
    details(picture, part)
    return picture, near, part, lit(s, [(tuple(v * K for v in at), reach * K, power, FLAME) for at, reach, power in LIGHTS])


def save_depth(near, path, floor=None):
    """Red and green hold how near a dot is. Blue holds the floor plan, one dot per step along x and y: 1 free, 2 taken."""
    steps = np.where(near < -1e8, 0, np.clip(np.round((near + 100) * 64), 1, 65535)).astype(int)
    plan = steps * 0
    if floor is not None:
        plan[:floor.shape[1], :floor.shape[0]] = 1 + floor.T
    Image.fromarray(np.stack([steps >> 8, steps & 255, plan], -1).astype(np.uint8)).save(path, optimize=True)


def main():
    """The place by day and by night, and how near every dot is, so that people can stand behind things"""
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'places')
    picture, near, part, light = scene()
    for mood, shown in zip(MOODS, shine(dress('camp', picture, part, (GROUND, EARTH)), near, part, light)):
        Image.fromarray(shown).save(os.path.join(out, f'camp-{mood}.png'), optimize=True)
    save_depth(near, os.path.join(out, 'camp-depth.png'))


if __name__ == '__main__':
    main()
