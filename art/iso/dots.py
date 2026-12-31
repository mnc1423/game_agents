"""Turns simple 3D shapes into pixel art seen at an angle: one ray per dot, few flat tones, dark outlines.

World: x runs down to the right, y down to the left, z up. One step along x or y is one dot sideways and half a dot down.
"""
import math
import numpy as np
from PIL import Image

RIGHT = np.array([1, -1, 0]) / math.sqrt(2)
VIEW = np.array([math.sqrt(3 / 8), math.sqrt(3 / 8), .5])          # towards the viewer
UP = np.cross(VIEW, RIGHT) * -1
if UP[2] < 0:
    UP = -UP
ZOOM = math.sqrt(2)
INK = (26, 18, 32)
SUN = np.array([.25, .75, .9]) / np.linalg.norm([.25, .75, .9])    # the left side of a thing is lighter than its right side


def ramp(text):
    """line, shade, middle, light, shine"""
    return np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in text.split()], float)


def turn(yaw=0., pitch=0., roll=0.):
    """columns: the thing's own left, front and up. Yaw 0 looks at the viewer, more turns it to the right of the picture."""
    a = math.radians(45 - yaw)
    front = np.array([math.cos(a), math.sin(a), 0])
    left = np.array([math.sin(a), -math.cos(a), 0])
    up = np.array([0, 0, 1.])
    p, r = math.radians(pitch), math.radians(roll)
    front, up = front * math.cos(p) - up * math.sin(p), up * math.cos(p) + front * math.sin(p)
    left, up = left * math.cos(r) + up * math.sin(r), up * math.cos(r) - left * math.sin(r)
    return np.stack([left, front, up], 1)


def project(p, middle):
    p = np.asarray(p, float)
    return middle[0] + ZOOM * p @ RIGHT, middle[1] - ZOOM * p @ UP


class Stage:
    def __init__(self, wide, tall, middle):
        self.size, self.middle, self.shapes, self.windows = (tall, wide), middle, [], []
        sx, sy = np.meshgrid(np.arange(wide) + .5 - middle[0], np.arange(tall) + .5 - middle[1])
        self.start = (sx[..., None] * RIGHT - sy[..., None] * UP) / ZOOM

    # every shape: how a ray meets it -> (distance towards the viewer, normal, own coordinates -1..1)
    def add(self, kind, at, size, colour, part, axes=None, look=None, lift=0., shadow=True, glow=False):
        self.shapes.append(dict(kind=kind, at=np.array(at, float), size=np.array(size, float), colour=colour, part=part,
                                axes=np.eye(3) if axes is None else axes, look=look, lift=lift, shadow=shadow, glow=glow))

    def box(self, a, b, colour, part, **more):
        a, b = np.array(a, float), np.array(b, float)
        self.add('box', (a + b) / 2, (b - a) / 2, colour, part, **more)

    def ball(self, at, size, colour, part, **more):
        self.add('ball', at, np.broadcast_to(size, 3), colour, part, **more)

    def limb(self, a, b, ra, rb, colour, part, **more):
        a, b = np.array(a, float), np.array(b, float)
        n = max(2, int(np.linalg.norm(b - a) / (.4 * max(.6, min(ra, rb)))) + 1)
        for i in range(n + 1):
            u = i / n
            self.ball(a + (b - a) * u, ra + (rb - ra) * u, colour, part, **more)

    def post(self, at, radius, tall, colour, part, **more):
        self.add('post', (at[0], at[1], at[2] + tall / 2), (radius, radius, tall / 2), colour, part, **more)

    @staticmethod
    def meet(s, start, way, far=True):
        """far: the last point along the way, else whether anything is hit after a small distance"""
        o = (start - s['at']) @ s['axes'] / s['size']
        d = way @ s['axes'] / s['size']
        d = np.broadcast_to(d, o.shape)
        with np.errstate(all='ignore'):
            if s['kind'] == 'box':
                d = np.where(np.abs(d) < 1e-9, 1e-9, d)
                t1, t2 = (-1 - o) / d, (1 - o) / d
                lo, hi = np.minimum(t1, t2).max(-1), np.maximum(t1, t2).min(-1)
            else:
                k = np.array([1, 1, 1.]) if s['kind'] == 'ball' else np.array([1, 1, 0.])
                a, b, c = (d * d * k).sum(-1), 2 * (o * d * k).sum(-1), (o * o * k).sum(-1) - 1
                q = b * b - 4 * a * c
                root = np.sqrt(np.maximum(q, 0))
                lo, hi = (-b - root) / (2 * a), (-b + root) / (2 * a)
                lo, hi = np.where(q < 0, 1., lo), np.where(q < 0, 0., hi)
                if s['kind'] == 'post':
                    t1, t2 = (-1 - o[..., 2]) / d[..., 2], (1 - o[..., 2]) / d[..., 2]
                    lo, hi = np.maximum(lo, np.minimum(t1, t2)), np.minimum(hi, np.maximum(t1, t2))
        hit = hi >= lo
        if not far:
            return hit, lo, hi
        p = o + d * hi[..., None]
        if s['kind'] == 'ball':
            n = p / s['size']
        else:
            side = np.abs(p)
            if s['kind'] == 'post':
                n = np.where((side[..., 2:] > .9999), [0, 0, 1.] * np.sign(p), p * [1, 1, 0])
            else:
                n = (side >= side.max(-1, keepdims=True) - 1e-7) * np.sign(p)
        n = n @ s['axes'].T
        return hit, hi, n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9), p

    def draw(self, colours, lights=(), sun=.75, base=.18, ring=True, steps=(.22, .48, .80), tint=None, floor_shadow=True, edges=True, tidy=True):
        """lights: (place, reach, strength, colour). Gives the picture, and for every dot the distance and the part."""
        tall, wide = self.size
        near = np.full((tall, wide), -1e9)
        normal, colour, part = np.zeros((tall, wide, 3)), np.full((tall, wide), -1), np.zeros((tall, wide), int)
        shift, glow = np.zeros((tall, wide)), np.zeros((tall, wide), bool)
        names = list(colours)
        for s in self.shapes:
            # only the part of the picture that the shape can reach
            x, y = project(s['at'], self.middle)
            r = ZOOM * self.reach(s) + 2
            view = np.s_[max(0, int(y - r)):max(0, int(y + r) + 1), max(0, int(x - r)):max(0, int(x + r) + 1)]
            start = self.start[view]
            if not start.size:
                continue
            hit, t, n, p = self.meet(s, start, VIEW)
            hit &= t + s['lift'] > near[view]
            if s['look']:
                world = start + t[..., None] * VIEW
                c, d = s['look'](p, world, n)                       # names of colours (or None: nothing there) and a shift of the tone
                c = np.broadcast_to(np.asarray(c, dtype=object), hit.shape)
                hit = hit & (c != None)                             # noqa: E711
                index = np.zeros(hit.shape, int)
                for name in set(c[hit]):
                    index[c == name] = names.index(name)
                shift[view][hit] = np.broadcast_to(d, hit.shape)[hit]
                colour[view][hit] = index[hit]
            else:
                colour[view][hit], shift[view][hit] = names.index(s['colour']), 0
            near[view][hit], normal[view][hit], part[view][hit], glow[view][hit] = (t + s['lift'])[hit], n[hit], s['part'], s['glow']
        on = colour >= 0
        spot = self.start + near[..., None] * VIEW
        tone = base + sun * np.maximum(0, normal @ SUN) * (1 - self.dark(spot + normal * .4, SUN, on) * .75 if floor_shadow else 1) + shift
        warm = np.zeros((tall, wide, 3))
        for place, reach, strength, c in lights:
            to = np.array(place, float) - spot
            far = np.linalg.norm(to, axis=-1)
            way = to / far[..., None]
            seen = 1 - self.dark(spot + normal * .6, way, on, far - 1)
            power = strength * np.clip(1 - far / reach, 0, 1) * (.35 + .65 * np.maximum(0, (normal * way).sum(-1))) * seen
            tone += power
            warm += np.floor(power[..., None] * 5 + .5) / 5 * np.array(c)
        self.seen = near, normal, part, on, spot, glow
        level = 1 + np.digitize(tone, steps)
        level[glow] = 4
        if tidy:
            level = self.calm(level, colour, part, on)
        table = np.stack([colours[k] for k in names])
        o = table[np.where(on, colour, 0), level]
        if tint is not None:
            o = np.where(glow[..., None], o, o * tint)
        o = np.where(glow[..., None], o, o * (1 + warm))
        if edges:
            line = np.zeros_like(on)
            for d in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                p, z, c = roll(part, d), roll(near, d), roll(colour, d)
                line |= on & (p > 0) & (p != part) & (z > near + 1.6)
            o[line] = (table[np.where(on, colour, 0), 0] * (1 if tint is None else tint))[line]
        alpha = on.copy()
        if ring:
            out = ~on & np.logical_or.reduce([roll(on, d) for d in ((0, 1), (1, 0), (0, -1), (-1, 0))])
            o[out] = INK
            alpha |= out
        picture = np.zeros((tall, wide, 4), np.uint8)
        picture[..., :3], picture[..., 3] = np.clip(o, 0, 255), alpha * 255
        picture[~alpha] = 0
        return picture, near, part

    def light(self, lights, around, moon=(0, 0, 0)):
        """The light on every dot of the last picture, as red, green and blue: what is everywhere, the moon, and lamps and fires.

        lights: (place, reach, strength, colour). Whatever stands between a lamp and a dot throws a shadow. A flame is not a
        point, so it is asked for at a few places next to each other, which makes the rim of the shadow soft."""
        near, normal, part, on, spot, glow = self.seen
        out = np.zeros((*on.shape, 3)) + around
        out += np.maximum(0, normal @ SUN)[..., None] * (1 - self.dark(spot + normal * .4, SUN, on))[..., None] * moon
        for place, reach, strength, colour in lights:
            for shift in ((-1, 0, 0), (1, 0, 1.2), (0, -1, 1.2), (0, 1, 0)):
                to = np.array(place, float) + 1.6 * np.array(shift) - spot
                far = np.linalg.norm(to, axis=-1)
                way = to / far[..., None]
                close = np.clip(1 - far / reach, 0, 1) ** 1.6
                seen = np.zeros(on.shape)
                lit = on & (close > .01)
                seen[lit] = 1 - self.dark(spot + normal * .6, way, lit, far - 2)[lit]
                out += (strength / 4 * close * (.3 + .7 * np.maximum(0, (normal * way).sum(-1))) * seen)[..., None] * colour
        out[glow] = 1.25
        return out

    @staticmethod
    def reach(s):
        """the radius of a ball round the whole shape"""
        a, b, c = s['size']
        return max(a, b, c) if s['kind'] == 'ball' else math.sqrt(a * a + b * b + c * c)

    def dark(self, spot, way, on, limit=None):
        """whether something stands between each dot and the light"""
        rows, cols = np.nonzero(on)
        spot, way = spot[rows, cols], np.broadcast_to(way, spot.shape)[rows, cols]
        limit = None if limit is None else limit[rows, cols]
        hidden = np.zeros(len(rows), bool)
        for s in self.shapes:
            if not s['shadow']:
                continue
            to = s['at'] - spot
            along = (to * way).sum(-1)
            r = self.reach(s)
            can = np.flatnonzero(~hidden & (along > -r) & ((to * to).sum(-1) - along ** 2 < r * r) & (True if limit is None else along - r < limit))
            if len(can):
                hit, lo, hi = self.meet(s, spot[can], way[can], far=False)
                hidden[can] = hit & (hi > .8) & (lo > .05) & (True if limit is None else lo < limit[can])
        o = np.zeros(on.shape, bool)
        o[rows, cols] = hidden
        return o

    @staticmethod
    def calm(level, colour, part, on):
        """no lone dot of another tone"""
        for _ in range(2):
            count = np.stack([sum((roll(np.where(on, level, 0), (i, j)) == k) & (roll(part, (i, j)) == part) & (roll(colour, (i, j)) == colour)
                                  for i in (-1, 0, 1) for j in (-1, 0, 1)) for k in range(5)])
            own = np.take_along_axis(count, level[None], 0)[0]
            level = np.where((own < 3) & (count.max(0) >= 4), count.argmax(0), level)
        return level


def roll(q, d):
    o = np.zeros_like(q)
    h, w = q.shape
    a, b = d
    o[max(0, a):h + min(0, a), max(0, b):w + min(0, b)] = q[max(0, -a):h + min(0, -a), max(0, -b):w + min(0, -b)]
    return o


def save(picture, path, zoom=1):
    image = Image.fromarray(picture)
    image.resize((image.width * zoom, image.height * zoom), Image.NEAREST).save(path, optimize=True)
