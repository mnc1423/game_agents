"""The camp between the signal hill and the trout stream. Needs Pillow and NumPy: python art/iso/bigcamp.py [FOLDER]

Writes camp-day, camp-night, camp-dim and camp-depth to art/places. The clearing in the middle is built in camp.py.
"""
import math, os, sys
import numpy as np
from PIL import Image
import camp
from camp import DAY, K, noise, chance, pine, oak, bush, log, save_depth
from dots import Stage, SUN
from paint import painted_as
from places import COLOURS, raised, reeds, tufts, dummy, target, fence, ripples, lamppost
from light import FLAME, MOODS, shine

SIDE, TOP = 280, 180
LIGHTS = [((126, 126, 11), 110, 2.8), ((179, 99, 20), 56, 2),
          ((102, 92, 25), 52, 1.3), ((88, 41, 45), 55, 2), ((196, 146, 26), 52, 2)]


def bend(y):
    return 216 + 9 * np.sin(y / 29) + 4 * np.sin(y / 13)


def height(x, y):
    # A flight of shallow turf steps up the west spur.
    return np.rint(20 * np.clip(np.floor((146 - x) / 7), 0, 6) / 6) * (y < 70)


def soil(q, w, n):
    x, y, z = w.transpose(2, 0, 1)
    grit = noise(x, y, 6) - .5
    stream = np.abs(x - bend(y))
    path = (np.hypot(x - 126, y - 126) < 37 + 10 * grit)
    path |= (np.abs(y - 134 - 5 * np.sin(x / 18)) < 7 + grit * 6) & (x > 120)
    path |= (np.abs(x - 150 + .32 * (80 - y)) < 6 + grit * 5) & (y < 125) & (y > 42)
    path |= (np.abs(y - 48) < 6 + grit * 4) & (x < 146) & (x > 58)
    path |= (np.abs(y - 142 + .42 * (x - 88)) < 6 + grit * 5) & (x < 106) & (x > 34)
    top = np.where(path, 'path', np.where(stream < 19 + grit * 4, 'stone', 'grass'))
    layer = z - height(x, y) + grit * 3
    return np.where(n[..., 2] > .5, top, np.where(layer > -3, 'grass', 'earth')), grit * .33 - .12 * (layer < -10)


def step(q, w, n):
    x, y, z = w.transpose(2, 0, 1)
    edge = abs(y-48) < 11 + 6*(noise(x,y,4)-.5)
    return np.where(edge, 'stone', 'grass'), (noise(x,y,4)-.5)*.23 + .22*(n[...,2]<.5)


def land(s):
    def water(q, w, n):
        x, y = w[..., 0], w[..., 1]
        return 'water', ripples(x, y, np.abs(x - bend(y)) / 14)
    for y in range(0, SIDE, 10):
        bank = round(bend(y + 5))
        left = round(8 + 5 * math.cos(y / 17) + max(0, y - 235) * .65)
        right = round(271 + 6 * math.sin(y / 21) - max(0, y - 223) * .56)
        right += round(6*math.sin(y*.37))
        if y == 270:
            left, right = 85, 237
        def block(a, b, z):
            s.box((a, y, -22), (b, y + 10, z), 'grass', 1, look=soil, shadow=False)
        block(left, bank - 14, 0)
        block(bank + 14, right, 0)
        if y >= 100 and y < 270:
            r = 1 + chance(y)*4 if y%30 else 1
            s.ball((right-1,y+5,-4), (r,r, r*.83), 'stone', 1400+y)
            if y%30 == 0:
                s.limb((right-1,y+3,0), (right+2,y+7,-12), 1,.25,'bark',1500+y)
        s.box((bank - 14, y, -22), (bank + 14, y + 10, -5), 'water', 3, look=water, shadow=False)
        if y < 70:
            s.box((left, y, 0), (103, y+10, 20), "grass", 1, look=soil, shadow=False)
            for x in range(103, 139, 7):
                s.box((x, y, 0), (x+7, y+10, height(x+.5, y)), "grass", 1, look=step, shadow=False)
        s.plan[left:right, y:y+10] = False
        s.plan[bank-14:bank+14, y:y+10] = True
    # Granite under the lip, with trailing shrubs above the tent.
    for i in range(14):
        x = 15 + 8*i
        h = height(x, 62)
        s.ball((x, 70, h*.38), (7, 5, h*.6), 'stone', 1300+i)
        if i%3 != 1:
            raised(s, h-3, bush, x, 68, 5, 1320+i)
    s.plan[:140, 69:71] = True
    s.plan[188:237, 129:141] = False
    s.plan[188:237, 126:129] = s.plan[188:237, 141:144] = True


def crossing(s):
    for x in range(188, 236, 4):
        s.box((x, 126, -1.6), (x + 3.85, 144, .1), 'wood', 500 + x % 3)
    for y in (127, 143):
        for x in (189, 212, 235):
            s.post((x, y, -5), 1.3, 16, 'bark', 505)
            s.post((x, y, 10), 1.5, 1, 'wood', 506)
        s.limb((189, y, 9), (235, y, 9), .8, .8, 'wood', 507)
    lamppost(s, 196, 146, 508)
    # A float and a creel beside the unattended rod.
    s.limb((188, 192, 0), (215, 189, 19), .75, .28, 'wood', 510)
    s.limb((215, 189, 19), (215, 189, -4), .2, .2, 'canvas', 511)
    s.ball((215, 189, -4), 1.3, 'red', 512)
    s.post((184, 196, 0), 3, 5, 'hay', 513)
    s.post((184, 196, 5), 2.4, .3, 'dark', 514)
    for y in (50, 105, 182, 225, 251):
        x = bend(y) + 3
        s.ball((x, y, -4.9), (4, 1.2, .4), 'blue', 515)
        s.ball((x-4, y, -4.8), (1.6, 1.7, .3), 'blue', 516)


def watch(s):
    fence(s, (38, 27), (90, 27), 520)
    fence(s, (38, 27), (38, 61), 520)
    lamppost(s, 88, 41, 524)
    s.post((47, 34, 0), .9, 42, 'wood', 526)
    for i in range(6):
        s.box((47 + i * 3, 34, 30 + math.sin(i) + i * .65),
              (50 + i * 3, 35, 41 + math.sin(i)), 'red' if i != 2 else 'gold', 527)


def clearing(s):
    # Borrow the furniture in model units, leaving the small island and its trees behind.
    for p in camp.build().shapes:
        if p["part"] < 300 or p["part"] == 411:
            continue
        p["at"] = p["at"] / K + [52, 52, 0]
        p["size"] /= K
        if p['look']:
            p['look'] = lambda q, w, n, look=p['look']: look(q, (w - [52, 52, 0]) * K, n)
        s.shapes.append(p)
    # A lute against a bench.
    log(s, (115, 201, 3), (135, 201, 3), 3, 540)
    s.ball((119, 208, 5), (4, 2, 5), 'hay', 541)
    s.ball((119, 210, 6), 1.4, 'dark', 542)
    s.limb((119, 208, 7), (126, 207, 21), 1.2, 1, 'wood', 543)
    for i in (-1, 1):
        s.limb((119+i, 210, 3), (126+i, 208, 20), .18, .18, 'canvas', 544)
        s.ball((126+i, 207, 20), 1, 'gold', 545)


def woods(s):
    rng = np.random.default_rng(24)
    for i in range(32):
        x, y = (19 + 16*i, 11) if i < 16 else (17, 20 + 15*(i-16))
        if abs(x - bend(y)) < 16:
            continue
        h = rng.integers(33, 73)
        if i in (9, 10):
            continue
        x += round(5*math.sin(i*4))
        y += round(5*math.cos(i*2))
        raised(s, height(x, y), oak if i%4 == 2 and i > 4 else pine, x, y, h, 600+i*10)
    for i, (x, y, h) in enumerate(((36, 222, 46), (70, 252, 38), (123, 263, 44),
                                    (250, 82, 49), (253, 183, 30), (176, 36, 44), (38, 92, 43))):
        (pine if i%2 else oak)(s, x, y, h, 940+i*10)
    for i in range(70):
        x, y = rng.integers(22, 252, 2)
        if abs(x - bend(y)) < 20 or (60 < x < 177 and 63 < y < 190):
            continue
        if (185 < x < 214 and 188 < y < 226) or (100 < x < 145 and 188 < y < 218) or y < 72 or abs(y-135) < 14 or (175 < x < 210 and 176 < y < 210):
            continue
        bush(s, x, y, rng.uniform(4, 11), 1100+i)
    for i, y in enumerate(range(15, 265, 9)):
        x = bend(y) + (-1 if i%2 else 1)*15
        if abs(y-135) > 16:
            r = 2 + 4*chance(i)
            s.ball((x, y, -1), (r, r*.82, r), 'stone', 1200+i)
    reeds(s, [(bend(y)-16, y) for y in (48, 90, 162, 208, 237)], 1250)
    tufts(s, [(x, 256+5*math.sin(x)) for x in range(63, 180, 7)], 1260)


def plan(s):
    # Test only the cells under each prop.
    for p in s.shapes:
        if not p['shadow']:
            continue
        r = np.abs(p['axes']) @ p['size']
        a, b = np.maximum(0, np.floor(p['at']-r).astype(int))[:2]
        u, v = np.minimum(SIDE, np.ceil(p['at']+r).astype(int))[:2]
        if a >= u or b >= v:
            continue
        x, y = np.mgrid[a:u, b:v] + .5
        for z in (2.5, 5, 8, 14):
            q = (np.stack([x, y, height(x,y)+z], -1) - p['at']) @ p['axes'] / p['size']
            if p['kind'] == 'box':
                inside = np.abs(q).max(-1)
            elif p['kind'] == 'post':
                inside = np.maximum(np.hypot(q[...,0], q[...,1]), abs(q[...,2]))
            else:
                inside = np.linalg.norm(q, axis=-1)
            s.plan[a:u,b:v] |= inside < 1


def build():
    s = Stage(1180, 820, (590, TOP))
    s.plan = np.ones((SIDE, SIDE), bool)
    land(s)
    crossing(s)
    raised(s, 20, watch)
    target(s, 35, 148, 0)
    dummy(s, 38, 174, 0)
    woods(s)
    clearing(s)
    plan(s)
    # A basket that only the painting has.
    s.plan[190:200, 208:218] = True
    for p in s.shapes:
        p['at'] *= K
        p['size'] *= K
        if p['look']:
            p['look'] = lambda q, w, n, look=p['look']: look(q, w/K, n)
    return s


def sunlight(s):
    # Group parallel sun rays by where they cross z=0. Only test nearby rays.
    near, normal, part, on, spot, glow = s.seen
    start = spot[on] + normal[on] * .4
    slope = SUN[:2] / SUN[2]
    def cell(p):
        return np.floor((p[..., :2] - p[..., 2:] * slope) / 32).astype(int) + 12
    x, y = cell(start).T
    key = 48*x + y
    order = key.argsort()
    cut = np.searchsorted(key[order], np.arange(48*48+1))
    shade = np.zeros(len(start), bool)
    for p in s.shapes:
        if not p['shadow']:
            continue
        r = abs(p['axes']) @ p['size']
        d = np.r_[r[:2] + slope*r[2], 0]
        a, b = cell(p['at'] - d)
        u, v = cell(p['at'] + d)
        ids = np.concatenate([order[cut[i*48+b]:cut[i*48+v+1]] for i in range(a,u+1)])
        hit, low, high = s.meet(p, start[ids], SUN, far=False)
        shade[ids] |= hit & (high > .8) & (low > .05)
    sun = np.maximum(0, normal @ SUN)
    sun[on] *= ~shade
    return sun[...,None]


def main(out):
    os.makedirs(out, exist_ok=True)
    s = build()
    picture, near, part = s.draw(COLOURS, floor_shadow=False, **DAY)
    for seed in range(4):
        camp.details(picture, part, seed)
    # Its pieces were matched in tone when they were put together.
    painted = painted_as('camp', picture)
    _, normal, _, on, spot, glow = s.seen
    sun = sunlight(s)
    moon, flames = [.20, .23, .38] + sun * [.16, .20, .32], np.zeros_like(normal)
    for at, reach, power in LIGHTS:
        to = np.array(at)*K - spot
        far = np.linalg.norm(to, axis=-1)
        way = to / np.maximum(far[..., None], .001)
        close = np.clip(1 - far/(reach*K), 0, 1)**1.6
        lit = on & (close > .01)
        lit &= ~s.dark(spot + normal*.6, way, lit, far-2)
        flames += (power * close * lit * (.3 + .7*np.maximum(0, (normal*way).sum(-1))))[..., None] * FLAME
    lights = [.42, .40, .34] + sun * .7, moon + flames, moon + flames * .72
    for light in lights:
        light[glow] = 1
    for mood, shown in zip(MOODS, shine(picture if painted is None else painted, near, part, lights)):
        Image.fromarray(shown).save(os.path.join(out, f'camp-{mood}.png'), optimize=True)
    # A second square in blue, beside the floor plan: how high the ground is, plus 32.
    plan = np.zeros((SIDE * 2, SIDE), int)
    plan[:SIDE] = 1 + s.plan
    x, y = np.mgrid[:SIDE, :SIDE] + .5
    plan[SIDE:] = 32 + height(x, y)
    save_depth(near, os.path.join(out, 'camp-depth.png'), plan - 1)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'places'))
