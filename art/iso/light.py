"""The light on a finished picture: day, night, and the night while the flames burn low. Needs NumPy.

A stage is painted in even daylight. Where the sun, the moon, a lamp or a fire reaches, and what throws a shadow, comes from
the shapes behind the painting, so a new lamp or a moved table needs no new painting.
"""
import numpy as np

MOODS = 'day', 'night', 'dim'
FLAME = (1.0, .66, .36)
LEVELS = 9            # so many steps from dark to bright: smooth light does not belong into pixel art


def through(s, windows, way):
    """Which dots a sun or a moon in this direction reaches through a window: (across, at, z, wide, tall) of each.

    across: 0 for a window in the wall where x is 0, and 1 where y is 0."""
    near, normal, part, on, spot, glow = s.seen
    way = np.array(way, float) / np.linalg.norm(way)
    shine, reach = np.zeros(on.shape, bool), np.full(on.shape, 1e9)
    for axis, at, z, wide, tall in windows:
        t = -spot[..., axis] / way[axis]                       # as far as the wall
        u, v = (spot[..., 1 - axis] + t * way[1 - axis] - at) / wide, (spot[..., 2] + t * way[2] - z) / tall
        pane = (np.abs(u - .5) < .44) & (np.abs(v - .5) < .42) & (np.abs(u - .5) > .05) & (np.abs(v - .5) > .06)
        # Only from inside the room: the wall itself gets nothing.
        here = on & pane & (spot[..., axis] > 3)
        shine |= here
        reach[here] = t[here]
    return (shine & ~s.dark(spot + normal * .4, way, shine, reach - 6))[..., None] * np.maximum(.25, normal @ way)[..., None]


def lit(s, lights, indoors=False, windows=()):
    """The light on every dot by day, at night, and at night with the flames at their lowest"""
    if indoors:
        day, night = s.light([], .80, (.20, .19, .16)), dict(around=(.21, .20, .31), moon=(.05, .06, .11))
        day = day + through(s, windows, (-1, .22, .95)) * [.95, .78, .42]
    else:
        day, night = s.light([], .70, (.42, .40, .34)), dict(around=(.20, .23, .38), moon=(.16, .20, .32))
    moon, flames = s.light([], **night), s.light(lights, 0) if lights else 0
    if windows:
        moon = moon + through(s, windows, (-1, .22, .95)) * [.34, .46, .78]
    glow = s.seen[-1]
    out = [day, moon + flames, moon + flames * .72]
    for light in out:
        light[glow] = 1
    return out


def even(light, near, part):
    """The light without the small steps of the shapes: each dot takes the middle of those next to it that lie on the same thing"""
    total, count = np.zeros_like(light), np.zeros(part.shape)
    high, wide = part.shape
    for y in range(-2, 3):
        for x in range(-2, 3):
            here = np.s_[max(0, y):high + min(0, y), max(0, x):wide + min(0, x)]
            there = np.s_[max(0, -y):high + min(0, -y), max(0, -x):wide + min(0, -x)]
            same = (part[here] == part[there]) & (np.abs(near[here] - near[there]) < 6)
            total[here] += light[there] * same[..., None]
            count[here] += same
    return total / count[..., None]


def bands(light):
    """Few steps of brightness instead of a smooth run, with a woven border between two of them"""
    high, wide = light.shape[:2]
    y, x = np.mgrid[:high, :wide]
    weave = ((x + y) % 2 - .5) * .5
    bright = light.max(-1)
    root = np.sqrt(np.clip(bright, .001, 1.6))
    # Only where the light changes: a flat wall in even light stays flat.
    slope = np.hypot(*np.gradient(root * LEVELS))
    step = np.maximum(1, np.floor(root * LEVELS + .5 + weave * .5 * ((slope > .012) & (slope < .5)))) / LEVELS
    return light * (step ** 2 / np.maximum(bright, .001))[..., None]


def shine(picture, near, part, lights):
    """The picture in each of these lights"""
    solid = picture[..., 3] > 0
    rim = solid & (part == 0)
    for mood, light in zip(MOODS, lights):
        light = even(light, near, part)
        if mood != 'day':
            light = bands(light)
        # The rim round the stage belongs to no thing. It is as dark as it gets.
        light[rim] = np.minimum(light[solid & ~rim].min(0) * 1.2, 1)
        colour = picture[..., :3] * light
        # What gets more light than there is goes towards white and yellow instead of a flat colour.
        colour += np.maximum(0, colour - 255).sum(-1, keepdims=True) * [.25, .2, .12]
        out = picture.copy()
        out[..., :3] = np.clip(colour, 0, 255)
        out[~solid] = 0
        yield out
