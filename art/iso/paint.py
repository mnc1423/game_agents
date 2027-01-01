"""Paint a finished stage over. Needs Pillow and NumPy.

The whole stage in one picture, which GPT does well and in one style:

    python art/iso/paint.py card NAME FOLDER     write the stage as it has to be painted, and its furniture on magenta, to FOLDER
    python art/iso/paint.py whole NAME PICTURE   lay the painting on the stage, dot by dot, and keep it in art/painted
    python art/iso/paint.py things NAME PICTURE  the same for the furniture: art/painted/things
Then run places.py again, which adds the light.

Or one tile at a time with Nano Banana:

    python art/iso/paint.py setup FOLDER    make a folder with the stages, this script (as next.py) and CLAUDE.md, the rules for the browser session
    python art/iso/paint.py finish FOLDER NAME   keep a finished painting in art/painted; then run places.py again
    python FOLDER/next.py [NAME]            check the last picture, take it over, write the next job; NAME starts a stage

Whoever makes the pictures runs next.py after each one. A tile is 256 x 144 dots. Tiles run from the bottom to the top and
from right to left, and each shows the finished parts next to it, so that the pieces grow together. Nothing may move:
the depth pictures of the stages stay in use, so a picture that does not fit its stage is asked for again.
"""
import json, os, shutil, sys
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
WIDE, TALL, BIG = 256, 144, (1344, 756)
BACK = (28, 48, 44)
EDGE = 8                                     # dots left to the next tile, because pictures are weakest at their rim
STAR = (slice(112, 131), slice(223, 244))    # where Gemini puts its sign; the tile to the right or below covers it
REACH, FIT, TRIES = 4, .4, 3                # dots a picture may be off, how alike the edges must be, pictures per tile
K = 2.05

WOODS = 'layered needles and leaves, lit from the upper left, deep cool shade below'
# name: (dots above the back corner, which is in the middle; the ground; things at (x, y, z) in the measures of the stage)
STAGES = dict(
    camp=(134, 'Ground: grass with single tufts and tiny flowers, trodden bare earth with small stones and scattered leaves, a cut edge of brown soil with roots and pebbles.', [
        ((30, 50, 12), 'the red and cream striped tent: woven cloth with soft folds, seams, a few patches, shade inside the opening'),
        ((74, 74, 2), 'the fire ring: worn single stones with soot, ash and charred logs inside, but no flames'),
        ((74, 74, 17), 'the iron pot hanging from its three wooden legs, filled with thick golden stew'),
        ((44, 92, 3), 'a log to sit on: bark, rings on the cut end'), ((74, 44, 3), 'a log to sit on: bark, rings on the cut end'),
        ((104, 74, 3), 'a log to sit on: bark, rings on the cut end'), ((74, 104, 4), 'a log to sit on, with a small red book lying on it'),
        ((39, 118, 6), 'the stacked firewood: bark, pale cut ends with rings'), ((73, 124, 8), 'the tree stump with an axe stuck in it'),
        ((68, 26, 9), 'two stacked wooden crates: planks with grain, iron nails'), ((86, 25, 6), 'a wooden crate full of red apples and one green one'),
        ((102, 28, 6), 'the wooden barrel with iron bands'), ((97, 42, 3), 'a small iron bucket filled with blue water'),
        ((15, 96, 8), 'the wooden rack with a round blue shield with a gold rim'), ((127, 57, 14), 'the wooden signpost without writing, with a small hanging lantern'),
        ((80, 30, 24), 'the string of small lamps: plain yellow dots, no glow around them'), ((56, 116, 2), 'a rolled-up blanket'),
        ((120, 78, 0), 'flat stepping stones along the path'), ((25, 85, 2), 'small red toadstools'), ((118, 121, 2), 'small red toadstools'), ((104, 125, 2), 'grey stones with a little moss'),
        ((28, 6, 32), 'pines and bushes: ' + WOODS), ((6, 40, 26), 'pines: ' + WOODS), ((75, 6, 24), 'trees and bushes: ' + WOODS), ((112, 8, 22), 'trees and bushes: ' + WOODS), ((8, 95, 20), 'trees and bushes: ' + WOODS), ((12, 126, 18), 'pines: ' + WOODS)]),
    inn=(152, 'Floor: worn wooden planks with grain, nail heads, scratches and a few crumbs. Walls: rough plaster between dark beams, wooden panels below.', [
        ((9, 42, 14), 'the wide wooden stairs with a handrail and a red runner: worn steps'), ((72, 10, 27), 'the plank floor of the gallery on the upper storey'), ((72, 17, 34), 'the wooden railing of the gallery'),
        ((37, 1, 38), 'the plank door of a guest room'), ((69, 1, 38), 'the plank door of a guest room'), ((101, 1, 38), 'the plank door of a guest room'), ((53, 2, 42), 'a small wall lamp'), ((85, 2, 42), 'a small wall lamp'), ((116, 2, 42), 'a small wall lamp'),
        ((8, 86, 9), 'the stone fireplace: single stones with soot, a log with small yellow flames'), ((9, 86, 21), 'the wooden mantel with three bottles'), ((3, 86, 40), 'the stone chimney'),
        ((91, 22, 13), 'the shelf below the gallery, full of bottles and jars of coloured glass with small glints'), ((37, 19, 13), 'the wooden board with pinned paper notices, only thin lines on them, no readable writing'),
        ((20, 86, 0), 'the woven red and gold rug with a pattern'), ((1, 49, 39), 'a window with small panes'), ((1, 111, 35), 'a window with small panes')]),
    guestroom=(106, 'Floor: worn wooden planks with grain and nail heads. Walls: rough plaster between dark beams, wooden panels below.', [
        ((19, 23, 8), 'the bed with a blue patchwork quilt and a cream pillow'), ((7, 42, 8), 'a bedside chest with a candle in a holder'), ((45, 23, 6), 'a wooden travel chest with iron bands'),
        ((67, 6, 16), 'the wooden wardrobe with two doors and small brass knobs'), ((8, 66, 9), 'a small writing table with a sheet of paper and a blue vase of red flowers'), ((21, 66, 4), 'a wooden stool'),
        ((54, 50, 0), 'the woven red and gold rug with a pattern'), ((33, 1, 22), 'a window with small panes'), ((1, 66, 22), 'a window with small panes')]),
    market=(148, 'Ground: old grey paving stones with worn edges, cracks and grass in the gaps, a cut edge of brown soil.', [
        ((48, 30, 52), 'the red tiled roof: single tiles in rows, a few darker or mossy'), ((48, 36, 26), 'the shop front: plaster between dark beams, a green plank door, small windows with flower boxes, a hanging sign with a plain red mark, no writing'),
        ((74, 21, 26), 'the side wall: plaster between dark beams'), ((103, 24, 24), 'the market stall with a red and cream striped awning'), ((103, 22, 9), 'its counter with crates of fruit and vegetables'),
        ((26, 72, 24), 'the market stall with a purple and cream striped awning'), ((26, 72, 9), 'its counter with small bottles of coloured remedies and rolled bandages'),
        ((78, 78, 8), 'the round stone well with water, a wooden frame, a rope and a bucket'), ((58, 60, 20), 'an iron lamp post'), ((112, 58, 20), 'an iron lamp post'),
        ((113, 73, 5), 'a wooden crate'), ((117, 83, 6), 'a wooden barrel with iron bands'), ((22, 93, 6), 'a wooden barrel and a crate'), ((45, 102, 4), 'three tied cloth sacks of grain'), ((92, 110, 4), 'a simple wooden bench'),
        ((9, 20, 28), 'leafy trees: ' + WOODS), ((118, 118, 3), 'a small bush'), ((60, 118, 3), 'a small bush'), ((120, 8, 3), 'a small bush')]),
    library=(122, 'Floor: worn wooden planks with grain and nail heads. Walls: rough plaster between dark beams, wooden panels below.', [
        ((25, 5, 18), 'a tall bookshelf: single book spines of different height and colour, thin gold lines, no writing'), ((91, 5, 18), 'a tall bookshelf: single book spines of different height and colour, no writing'),
        ((5, 28, 18), 'a tall bookshelf with a wooden ladder leaning on it'), ((5, 93, 18), 'a tall bookshelf: single book spines of different height and colour, no writing'),
        ((59, 1, 24), 'a tall window with small panes'), ((1, 62, 24), 'a tall window with small panes'), ((65, 62, 8), 'the long wooden table with open books, a pile of books and a small brass lamp'),
        ((57, 48, 8), 'chairs with red backs'), ((73, 76, 8), 'chairs with red backs'), ((65, 82, 0), 'the woven blue rug with a gold border'), ((100, 26, 9), 'a globe on a wooden stand'),
        ((18, 64, 8), 'the red reading chair with soft cushions'), ((30, 95, 3), 'piles of old books on the floor'), ((106, 46, 3), 'a pile of old books on the floor'), ((30, 16, 3), 'a pile of old books on the floor'),
        ((65, 62, 34), 'a hanging iron lamp'), ((27, 100, 30), 'a hanging iron lamp')]),
    training=(130, 'Ground: grass with single tufts, a trampled sandy yard with footprints and a faded chalk ring, a cut edge of brown soil.', [
        ((25, 48, 13), 'a round straw target with painted rings and an arrow'), ((25, 74, 13), 'a round straw target with painted rings and an arrow'), ((25, 100, 13), 'a round straw target with painted rings and an arrow'),
        ((48, 32, 14), 'a training dummy of straw and sackcloth on a post, plain head without a face'), ((72, 28, 14), 'a training dummy of straw and sackcloth on a post, plain head without a face'),
        ((102, 22, 12), 'the wooden rack with swords and spears'), ((116, 52, 7), 'stacked straw bales tied with red cord'), ((64, 108, 4), 'a log to sit on: bark, rings on the cut end'),
        ((46, 121, 7), 'a wooden barrel full of water'), ((112, 84, 20), 'an iron lamp post'), ((92, 118, 2), 'a grey stone with a little moss'), ((113, 121, 3), 'small bushes'),
        ((70, 13, 7), 'the wooden fence'), ((13, 70, 7), 'the wooden fence'), ((20, 5, 26), 'trees: ' + WOODS), ((57, 5, 24), 'pines: ' + WOODS), ((98, 5, 22), 'trees: ' + WOODS), ((5, 45, 22), 'trees: ' + WOODS), ((5, 98, 22), 'pines: ' + WOODS)]),
    forest=(172, 'Ground: mossy grass with tufts, fallen leaves and roots, a narrow earth path, a cut edge of brown soil.', [
        ((30, 100, 0), 'the clear stream with ripples and pebbles along its banks'), ((100, 92, 0), 'the clear stream with ripples and pebbles along its banks'), ((82, 92, 0), 'a few stepping stones in the stream'),
        ((55, 77, 4), 'a hollow fallen log with moss and small red mushrooms beside it'), ((94, 70, 5), 'a tree stump with a basket full of berries'), ((64, 34, 5), 'a bush with red berries'), ((26, 66, 5), 'a bush with red berries'),
        ((108, 34, 5), 'a bush with red berries'), ((72, 76, 4), 'a bush with red berries'), ((97, 49, 2), 'small red mushrooms'), ((115, 106, 2), 'grey stones with a little moss'), ((36, 102, 2), 'a grey stone with a little moss'),
        ((20, 8, 34), 'tall trees: ' + WOODS), ((64, 8, 32), 'tall trees: ' + WOODS), ((110, 8, 30), 'tall trees: ' + WOODS), ((8, 38, 30), 'trees: ' + WOODS), ((40, 36, 24), 'an old oak: ' + WOODS), ((86, 30, 24), 'a pine: ' + WOODS), ((8, 76, 28), 'a pine: ' + WOODS), ((14, 118, 20), 'a pine: ' + WOODS)]),
    deepforest=(186, 'Ground: dark moss, roots, fallen needles and leaves, no path, a cut edge of brown soil.', [
        ((34, 34, 12), 'a very old tree with a dark hollow in its trunk'), ((36, 111, 6), 'a huge fallen trunk with moss'), ((97, 20, 4), 'boulders with moss'), ((62, 105, 2), 'small purple mushrooms'),
        ((28, 5, 36), 'tall pines: ' + WOODS), ((68, 8, 36), 'tall pines: ' + WOODS), ((107, 8, 32), 'tall pines: ' + WOODS), ((6, 50, 32), 'tall pines: ' + WOODS), ((6, 91, 30), 'tall pines: ' + WOODS)]),
    waterfall=(184, 'Ground: wet grass with tufts, pebbles at the water, a cut edge of brown soil.', [
        ((22, 56, 22), 'the waterfall: a sheet of falling water with light streaks'), ((46, 56, 0), 'the clear pool with ripples and foam'), ((51, 104, 0), 'the stream that leaves the pool'), ((24, 28, 30), 'the grey cliff with cracks, ledges and moss'),
        ((25, 78, 26), 'the grey cliff with cracks, ledges and moss'), ((72, 43, 3), 'grey boulders'), ((54, 7, 26), 'trees: ' + WOODS), ((80, 7, 28), 'pines: ' + WOODS)]),
    mine=(168, 'Ground: dusty brown earth fading into dry grass, a cut edge of soil.', [
        ((26, 18, 39), 'the grey hillside in split rock pillars'), ((54, 25, 13), 'the black mine mouth'), ((54, 28, 29), 'heavy timber lintel and props'),
        ((54, 44, 1), 'rusty rails on sleepers'), ((60, 100, 1), 'broken rail ends'), ((54, 66, 12), 'empty wooden mine cart with iron wheels'),
        ((86, 36, 7), 'heap of spoil stones'), ((86, 60, 1), 'broken boards'), ((33, 39, 22), 'old unlit lantern on a post'),
        ((70, 42, 1), 'gnawed bones'), ((14, 78, 18), 'dead trees with forked branches')]),
    ruins=(168, 'Ground: worn grey flagstones with grass in the joints and meadow at the edges, a cut edge of soil.', [
        ((28, 52, 14), 'broken side wall of an old hall'), ((39, 26, 25), 'back wall of weathered stone'), ((69, 26, 43), 'round arch of wedge stones'),
        ((32, 40, 19), 'hanging ivy'), ((52, 74, 14), 'row of broken stone columns'), ((94, 74, 24), 'last standing column'),
        ((49, 92, 4), 'fallen column in four drums'), ((56, 49, 14), 'cracked empty statue base'), ((19, 18, 28), 'oaks behind the walls')]),
    road=(168, 'Ground: a winding road of worn paving with missing stones and bare earth, grass on both sides, a cut edge of soil.', [
        ((30, 28, 36), 'large old oak'), ((84, 18, 30), 'pines behind the wagon'), ((25, 112, 5), 'low bushes'),
        ((26, 82, 5), 'low dry stone wall'), ((101, 76, 5), 'broken stretch of wall'), ((67, 82, 9), 'rounded milestone'),
        ((101, 45, 23), 'wooden signpost with two blank arms'), ((58, 40, 14), 'broken wooden wagon'), ((48, 50, 6), 'iron rimmed wheel'),
        ((78, 53, 2), 'loose wagon wheel lying flat')]),
    river=(164, 'Ground: grass with tufts, a bank of gravel, a trodden path, a cut edge of brown soil.', [
        ((30, 66, 0), 'the broad clear river with ripples'), ((92, 58, 0), 'flat stones to cross the river'), ((36, 94, 5), 'an old wooden rowing boat pulled up on the bank'), ((55, 81, 6), 'reeds'),
        ((40, 62, 3), 'grey boulders in the water'), ((22, 9, 28), 'pines: ' + WOODS), ((70, 6, 32), 'pines: ' + WOODS), ((110, 7, 28), 'pines: ' + WOODS)]),
    quarry=(204, 'Ground: pale trodden stone dust and brown earth with chips of stone, grass at the front, a cut edge of brown soil.', [
        ((16, 46, 30), 'the grey rock face, cut in steps: straight saw marks, cracks, moss on the ledges'), ((60, 14, 30), 'the grey rock face, cut in steps: straight saw marks, cracks, moss on the ledges'), ((28, 61, 10), 'a wooden ladder'),
        ((80, 34, 30), 'a wooden crane with a rope'), ((99, 30, 16), 'a cut block of stone hanging from the crane'), ((51, 54, 8), 'two cut blocks of stone, one on the other, a pickaxe leaning on them'), ((38, 88, 4), 'a cut block of stone'),
        ((104, 38, 4), 'a cut block of stone'), ((109, 17, 2), 'a heap of broken stone'), ((8, 44, 60), 'pines: ' + WOODS), ((42, 6, 60), 'pines: ' + WOODS)]),
)


# ---- where the tiles go

def fresh(todo, x, y):
    """The dots a tile at (x, y) will add: all that is still open, but no rim that another tile will show better."""
    cut = np.zeros((TALL, WIDE), bool)
    part = todo[y:y + TALL, x:x + WIDE]
    cut[:part.shape[0], :part.shape[1]] = part
    beyond = lambda rows, cols: todo[rows, cols].any()
    if y > 0 and beyond(slice(0, y), slice(x, x + WIDE)): cut[:EDGE] = False
    if x > 0 and beyond(slice(y, y + TALL), slice(0, x)): cut[:, :EDGE] = False
    if beyond(slice(y + TALL, None), slice(x, x + WIDE)): cut[-EDGE:] = False
    if beyond(slice(y, y + TALL), slice(x + WIDE, None)): cut[:, -EDGE:] = False
    cut[STAR] = False
    return cut


def tiles(solid):
    """Corners of the tiles in painting order"""
    todo, out = solid.copy(), []
    tall, wide = solid.shape
    def take(x, y):
        x, y = int(np.clip(x, 0, max(0, wide - WIDE))), int(np.clip(y, 0, max(0, tall - TALL)))
        new = fresh(todo, x, y)
        if new.sum() < 40:
            return False
        ys, xs = np.nonzero(new)
        todo[ys + y, xs + x] = False
        out.append((x, y))
        return True
    ys = np.nonzero(solid.any(1))[0]
    low, high = ys[0] - 6, ys[-1] + 7 - TALL
    rows = int(np.ceil((high - low) / 104)) + 1
    for y in np.linspace(high, low, rows).round().astype(int):
        y = int(np.clip(y, 0, tall - TALL))
        xs = np.nonzero(todo[y:y + TALL].any(0))[0]
        if not len(xs):
            continue
        left, right = xs[0] - 6, xs[-1] + 7
        count = max(1, int(np.ceil((right - left - WIDE) / 180)) + 1)
        places = np.linspace(right - WIDE, left, count) if count > 1 else [(left + right - WIDE) / 2]
        for x in places:
            take(round(float(x)), y)
    for _ in range(20):                      # whatever the rows left open
        ys, xs = np.nonzero(todo)
        if len(ys) < 40 or not take(xs[0] - 100, ys[0] - 50):
            break
    return out, todo


# ---- one tile

def shrink(path):
    """One dot per cell: the median of its middle, so that blurred borders do not count"""
    big = np.asarray(Image.open(path).convert('RGB')).astype(np.float32)
    tall, wide = big.shape[:2]
    out = np.zeros((TALL, WIDE, 3), np.float32)
    span = lambda i, n, all_: slice(int(round((i + .2) * all_ / n)), max(int(round((i + .2) * all_ / n)) + 1, int(round((i + .8) * all_ / n))))
    for j in range(TALL):
        for i in range(WIDE):
            out[j, i] = np.median(big[span(j, TALL, tall), span(i, WIDE, wide)].reshape(-1, 3), 0)
    return out


def edges(a):
    return np.hypot(*np.gradient(a.astype(np.float32) @ np.float32([.3, .59, .11])))


def fit(painted, guide, where):
    """How alike the edges are, and how far the picture has to move for that: (likeness, dx, dy), and the likeness unmoved"""
    a, b, best = edges(guide), edges(painted), []
    where = where.copy()
    r = REACH + 1
    where[:r] = where[-r:] = False
    where[:, :r] = where[:, -r:] = False
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            best.append((float(np.corrcoef(a[where], np.roll(b, (dy, dx), (0, 1))[where])[0, 1]), dx, dy))
    still = next(s for s, dx, dy in best if dx == dy == 0)
    return max(best), still


def moved(a, dx, dy):
    tall, wide = a.shape[:2]
    return a[np.clip(np.arange(tall) - dy, 0, tall - 1)][:, np.clip(np.arange(wide) - dx, 0, wide - 1)]


# ---- jobs

class Painting:
    def __init__(self, home, name):
        self.home, self.name, self.dir = home, name, os.path.join(home, 'work', name)
        self.layout = np.asarray(Image.open(os.path.join(self.dir, 'layout.png')).convert('RGBA'))
        self.solid = self.layout[..., 3] > 0
        self.plan, self.rest = tiles(self.solid)
        self.file = os.path.join(self.dir, 'state.json')
        self.state = json.load(open(self.file)) if os.path.exists(self.file) else dict(done=0, job=None)
        painted = os.path.join(self.dir, f'painted-{self.state["done"]:02d}.png')
        self.painted = np.asarray(Image.open(painted).convert('RGBA')).copy() if self.state['done'] else np.zeros_like(self.layout)

    def save(self):
        """The picture first and under a new name, so that a stop in between loses nothing"""
        if self.state['done']:
            Image.fromarray(self.painted).save(os.path.join(self.dir, f'painted-{self.state["done"]:02d}.png'))
        with open(self.file + '.new', 'w') as f:
            json.dump(self.state, f)
        os.replace(self.file + '.new', self.file)

    def cut(self, picture):
        x, y = self.plan[self.state['done']]
        return picture[y:y + TALL, x:x + WIDE]

    def guide(self):
        out = np.full((TALL, WIDE, 3), BACK, np.uint8)
        for layer in (self.cut(self.layout), self.cut(self.painted)):
            on = layer[..., 3] > 0
            out[on] = layer[..., :3][on]
        return out

    def prompt(self):
        (x0, y0), (head, ground, things) = self.plan[self.state['done']], STAGES[self.name]
        done, solid = self.cut(self.painted)[..., 3] > 0, self.cut(self.solid)
        named = []
        for (x, y, z), text in things:
            u, v = self.layout.shape[1] // 2 + K * (x - y) - x0, head + K * (x + y) / 2 - 2.51 * z - y0
            if 2 <= u < WIDE - 2 and 2 <= v < TALL - 2:
                side = ('upper ' if v < 48 else 'lower ' if v > 96 else '') + ('left' if u < 85 else 'right' if u > 171 else 'middle')
                named.append(f'- {side}: {text}.')
        lines = ['Redraw Image 1 as finished, hand-pixeled 2:1 isometric pixel art. It is one tile of a larger scene. Use Image 2 only as an example of pixel size, fine detail, outlines and shading. Do not copy any object from Image 2.', '',
                 'KEEP EXACTLY AS IN IMAGE 1:',
                 '- The camera angle, the framing and the position, size and outline of every object, also of objects cut off by the picture edge. No shift, no zoom, no crop. Add no new objects.',
                 '- One art pixel is a square of 5.25 x 5.25 picture pixels, on a grid of 256 x 144.']
        if not solid.all():
            lines.append('- The flat dark green area around the scene stays flat and empty.')
        if done.mean() > .03:
            parts = dict(right=done[:, 192:], left=done[:, :64], bottom=done[108:], top=done[:36])
            sides = [side for side, part in parts.items() if part.mean() > .25] or ['edge']
            lines.append(f'- The richly detailed part at the {" and ".join(sides)} is already finished. Keep it as it is, and paint the plainer rest so that lines, colours and textures run on across the border without a visible seam.')
        lines += ['', 'MAKE RICHER, everything in its place:'] + named + [f'- {ground}', '', 'STYLE:',
                  "- Crisp outlines one art pixel wide, in a dark tone of the object's own colour, never pure black.",
                  '- Three to four flat tones for each material. Calm, even daylight from the upper left, no shadows on the ground: the game adds light and shadows itself.',
                  '- No blur, no glow, no smooth gradients, no people, no animals, no text, no border.', '- Output in 16:9.', '']
        return '\n'.join(lines)

    def write_job(self):
        jobs = os.path.join(self.home, 'jobs')
        number = 1 + max([int(d[:2]) for d in os.listdir(jobs) if d[:2].isdigit()] or [0])
        self.state['job'] = f'{number:02d}-{self.name}-{self.state["done"] + 1:02d}-of-{len(self.plan):02d}'
        folder = os.path.join(jobs, self.state['job'])
        os.makedirs(folder)
        Image.fromarray(self.guide()).resize(BIG, Image.NEAREST).save(os.path.join(folder, '1-tile.png'))
        shutil.copyfile(os.path.join(self.home, 'work', 'style.png'), os.path.join(folder, '2-style.png'))
        with open(os.path.join(folder, 'prompt.txt'), 'w') as f:
            f.write(self.prompt())
        self.save()

    def results(self):
        folder = os.path.join(self.home, 'jobs', self.state['job'])
        found = []
        for i in range(1, TRIES + 1):
            stem = 'result' if i == 1 else f'result-{i}'
            hit = [p for p in (os.path.join(folder, stem + e) for e in ('.png', '.jpg', '.jpeg', '.webp')) if os.path.exists(p)]
            if not hit:
                break
            found.append(hit[0])
        return folder, found

    def check(self, path):
        """The tile brought down to dots and set right, or what is wrong with it"""
        wide, tall = Image.open(path).size
        if abs(wide / tall / (16 / 9) - 1) > .02 or wide < 1000:
            return None, f'The picture is {wide} x {tall}. It has to be 16:9 and at least 1000 wide.'
        tile, guide, solid, done = shrink(path), self.guide(), self.cut(self.solid), self.cut(self.painted)[..., 3] > 0
        (like, dx, dy), still = fit(tile, guide, solid)
        if like - still < .02:
            like, dx, dy = still, 0, 0
        print(f'likeness {like:.2f}, moved by {dx}, {dy}')
        if like < FIT:
            return None, 'Objects are not where they are in Image 1. Position, size and outline of everything must stay the same.'
        if max(abs(dx), abs(dy)) > REACH:
            return None, 'The whole picture is shifted against Image 1.'
        tile = moved(tile, dx, dy)
        if done.sum() > 500:                 # the same tone as the finished neighbours
            tile = tile + np.clip(np.median(self.cut(self.painted)[..., :3][done] - tile[done], 0), -24, 24)
        return np.clip(tile, 0, 255).astype(np.uint8), None

    def step(self):
        """Take over the newest picture if there is one. Returns what to tell the person at the browser."""
        if self.state['done'] == len(self.plan):
            return None
        if not self.state['job']:
            self.write_job()
            return f'Next job: jobs/{self.state["job"]}'
        folder, found = self.results()
        again = os.path.join(folder, 'again.txt')
        asked = len(open(again).read().splitlines()) if os.path.exists(again) else 0
        if len(found) <= asked:
            if asked >= TRIES:
                return f'Stop: jobs/{self.state["job"]} failed {TRIES} times. Tell the user.'
            return f'Still open: jobs/{self.state["job"]}' + (f', see again.txt, save as result-{asked + 1}.png' if asked else '')
        tile, wrong = self.check(found[-1])
        if wrong:
            with open(again, 'a') as f:
                f.write(wrong + '\n')
            return self.step()
        x, y = self.plan[self.state['done']]
        new = fresh(self.solid & (self.painted[..., 3] == 0), x, y)
        ys, xs = np.nonzero(new)
        self.painted[ys + y, xs + x] = np.dstack([tile, np.full((TALL, WIDE), 255, np.uint8)])[new]
        self.state.update(done=self.state['done'] + 1, job=None)
        self.save()
        self.preview()
        return self.step()

    def preview(self):
        """What is painted so far over the stage, dot for dot and three times as large"""
        out = np.where((self.painted[..., 3] > 0)[..., None], self.painted, self.layout)
        Image.fromarray(out).save(os.path.join(self.dir, 'so-far.png'))
        Image.fromarray(out).resize((out.shape[1] * 3, out.shape[0] * 3), Image.NEAREST).save(os.path.join(self.dir, 'so-far-large.png'))


# ---- from the painting to the game

def spread(a, where, r):
    """The sum of a over the dots of a square around each dot that belong to `where`"""
    a = np.pad(np.where(where[..., None], a, 0).astype(float), ((r + 1, r), (r + 1, r), (0, 0))).cumsum(0).cumsum(1)
    n = 2 * r + 1
    return a[n:, n:] - a[:-n, n:] - a[n:, :-n] + a[:-n, :-n]


def even(painted, day, part, ground):
    """The same tone over the whole ground, although every tile came out a little different"""
    out, colour = painted.astype(float), day[..., :3].astype(int)
    sandy = colour[..., 0] > colour[..., 1]
    for where in [np.isin(part, ground) & sandy, np.isin(part, ground) & ~sandy]:
        if where.sum() < 500:
            continue
        here = spread(painted[..., :3], where, 14) / np.maximum(spread(day[..., :3], where, 14), 1)
        whole = painted[..., :3][where].sum(0) / day[..., :3][where].sum(0)
        out[..., :3][where] *= np.clip(whole / np.maximum(here, .01), .82, 1.22)[where]
    return np.clip(out, 0, 255).astype(np.uint8)


def painted_as(name, day):
    """The painting of a stage, or None"""
    path = os.path.join(HERE, '..', 'painted', f'{name}.png')
    if not os.path.exists(path):
        return None
    painted = np.asarray(Image.open(path).convert('RGBA'))
    if painted.shape != day.shape or (painted[..., 3] != day[..., 3]).any():
        sys.exit(f'{name} no longer has the shape of its painting. Paint it again, or remove art/painted/{name}.png.')
    return painted


def dress(name, day, part, ground):
    """A stage in even daylight from its painting if there is one, else as it is"""
    painted = painted_as(name, day)
    return day if painted is None else even(painted, day, part, ground)


def furnish(name, room, near, part, pieces, ground):
    """Puts the drawings of the furniture into the room. Gives the picture and how near every dot is.

    pieces: for each the name of its drawing, and picture, nearness and part of its shape by itself. The drawing lies on the shape,
    middle on middle and foot on foot, and every dot is as near as the closest dot of the shape."""
    picture, near = dress(name, room, part, ground).copy(), near.copy()
    for drawing, shape, close, own in pieces:
        path = os.path.join(HERE, '..', 'painted', 'things', f'{drawing}.png')
        rows, cols = np.nonzero(own)
        if os.path.exists(path):
            sprite = np.asarray(Image.open(path).convert('RGBA'))
            shape = np.zeros_like(shape)
            top, left = rows.max() + 1 - sprite.shape[0], round((cols.min() + cols.max() + 1 - sprite.shape[1]) / 2)
            shape[top:top + sprite.shape[0], left:left + sprite.shape[1]] = sprite
        dots = np.argwhere(shape[..., 3] > 0)
        known = np.stack([rows, cols], 1)
        for y, x in dots:
            n = np.abs(known - (y, x)).sum(1).argmin()
            depth = close[tuple(known[n])]
            if depth > near[y, x]:
                near[y, x], picture[y, x] = depth, shape[y, x]
    return picture, near


SHEET = (200, 150)    # dots of a card with furniture


def onto(name):
    """The stage without furniture, the dots of its card, which is 4:3, and where it lies there"""
    from places import scene
    layout = scene(name, 'room')[0]
    tall, wide = layout.shape[:2]
    unit = -(-max(wide * 3, tall * 4) // 12)
    return layout, (unit * 4, unit * 3), (unit * 4 - wide) // 2, (unit * 3 - tall) // 2


def kinds(name):
    """Every kind of furniture once: its shape, cut out, and where it stands on which sheet. What an earlier place has too is left out."""
    from places import THINGS, scene
    out, x, y, tall, sheet = {}, 4, 2, 0, 1
    before = {kind for place in list(THINGS)[:list(THINGS).index(name)] for kind, *_ in THINGS[place]} if name in THINGS else ()
    for n, (kind, *_) in enumerate(THINGS.get(name, ())):
        if kind in out or kind in before:
            continue
        picture, _, part = scene(name, n)
        rows, cols = np.nonzero(part)
        cut = picture[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
        # A little room above, because a painted flame or mug may be higher than its shape.
        high, wide = cut.shape[0] + 8, cut.shape[1] + 8
        if x + wide > SHEET[0]:
            x, y, tall = 4, y + tall, 0
        if y > 2 and y + high > SHEET[1]:
            x, y, tall, sheet = 4, 2, 0, sheet + 1
        out[kind] = cut, sheet, x, y + 8
        x, tall = x + wide, max(tall, high)
    return out


def card(name, folder):
    layout, size, left, top = onto(name)
    page = Image.new('RGB', size, BACK)
    page.paste(Image.fromarray(layout), (left, top), Image.fromarray(layout))
    page.resize((size[0] * 3, size[1] * 3), Image.NEAREST).save(os.path.join(folder, f'{name}.png'))
    sheets = {}
    for cut, sheet, x, y in kinds(name).values():
        page = sheets.setdefault(sheet, Image.new('RGB', SHEET, (255, 0, 255)))
        page.paste(Image.fromarray(cut), (x, y), Image.fromarray(cut))
    for sheet, page in sheets.items():
        page.resize((SHEET[0] * 9, SHEET[1] * 9), Image.NEAREST).save(os.path.join(folder, f'{name}-things-{sheet}.png'))


def dots(big, size, scale, dx, dy):
    """One colour per dot of a card: the middle of what the painting has there. scale: picture pixels per dot"""
    out = np.zeros((size[1], size[0], 3), np.float32)
    tall, wide = big.shape[:2]
    span = lambda i, shift, end: slice(int(np.clip(round((i + .15) * scale + shift), 0, end - 1)), int(np.clip(round((i + .85) * scale + shift), 1, end)))
    for j in range(size[1]):
        row = big[span(j, dy, tall)]
        for i in range(size[0]):
            out[j, i] = np.median(row[:, span(i, dx, wide)].reshape(-1, 3), 0)
    return out


def whole(name, path):
    """Finds how the painting lies on the stage, up to a few pixels and a hundredth of its size, and takes it over"""
    layout, size, left, top = onto(name)
    solid = layout[..., 3] > 0
    big = np.asarray(Image.open(path).convert('RGB')).astype(np.float32)
    guide, mask = np.full((size[1], size[0], 3), BACK, np.float32), np.zeros((size[1], size[0]), bool)
    mask[top:top + solid.shape[0], left:left + solid.shape[1]] = solid
    guide[mask] = layout[solid][:, :3]
    # Compared a little out of focus, because the painting has far more small things in it than the stage.
    calm = lambda a: edges(np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))))
    want, first, soft = calm(guide), big.shape[1] / size[0], Image.open(path).convert('RGB')

    def like(scale, dx, dy):
        cut = soft.transform(size, Image.AFFINE, (scale, 0, dx, 0, scale, dy), Image.BILINEAR)
        return float(np.corrcoef(want[mask], calm(np.asarray(cut))[mask])[0, 1])
    best = max((like(first * s, dx, dy), first * s, dx, dy) for s in (.99, .995, 1, 1.005, 1.01) for dx in range(-9, 10, 2) for dy in range(-9, 10, 2))
    for step in (1, .5):
        _, scale, x, y = best
        best = max(best, *((like(scale * s, x + i * step, y + j * step), scale * s, x + i * step, y + j * step) for s in (.998, 1, 1.002) for i in (-1, 0, 1) for j in (-1, 0, 1)))
    print('likeness %.2f, %.3f pixels per dot, moved by %.1f, %.1f' % best)
    if best[0] < FIT:
        sys.exit('Things are not where they are on the stage. Ask for the picture again.')
    painted = dots(big, size, *best[1:])[top:top + solid.shape[0], left:left + solid.shape[1]]
    # Where the painting ends a little earlier than the stage, the nearest dot of it goes on.
    empty = np.abs(painted - BACK).max(-1) < 26
    empty |= np.abs(painted - np.median(big[:20], (0, 1))).max(-1) < 26
    for _ in range(6):
        for shift in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            here = empty & solid & ~np.roll(empty, shift, (0, 1))
            painted[here] = np.roll(painted, shift, (0, 1))[here]
            empty &= ~here
    rim = solid & np.logical_or.reduce([np.roll(~solid, d, (0, 1)) for d in ((0, 1), (1, 0), (0, -1), (-1, 0))])
    painted[rim] = 46, 26, 24
    keep(np.dstack([np.clip(painted, 0, 255).astype(np.uint8), solid * np.uint8(255)]), f'{name}.png')


def keep(picture, name):
    picture = picture.copy()
    picture[picture[..., 3] == 0] = 0
    path = os.path.join(HERE, '..', 'painted', name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(picture).save(path, optimize=True)


def alone(solid):
    """Only the largest piece that hangs together, not the rim of a neighbour"""
    left, best = np.pad(solid, 1), None
    while left.any():
        piece = np.zeros_like(left)
        piece[tuple(np.argwhere(left)[0])] = True
        while True:
            wide = np.logical_or.reduce([np.roll(piece, (y, x), (0, 1)) for y in (-1, 0, 1) for x in (-1, 0, 1)]) & left
            if (wide == piece).all():
                break
            piece = wide
        left &= ~piece
        if best is None or piece.sum() > best.sum():
            best = piece
    return best[1:-1, 1:-1]


def things(name, path, sheet=1):
    """Cuts the furniture out of its painting"""
    big = np.asarray(Image.open(path).convert('RGB')).astype(np.float32)
    page = dots(big, SHEET, big.shape[1] / SHEET[0], 0, 0)
    pink = np.minimum(page[..., 0], page[..., 2]) - page[..., 1]
    # Purple cloth and bottles are pinkish too, but only the card itself is bright in red and blue and has next to no green.
    solid = ~((pink > 100) & (page[..., 0] > 150) & (page[..., 2] > 150))
    empty = np.pad(~solid, 1)
    rim = empty[:-2, 1:-1] | empty[2:, 1:-1] | empty[1:-1, :-2] | empty[1:-1, 2:]
    for kind, (cut, on, x, y) in kinds(name).items():
        if on != sheet:
            continue
        # Everything that is nearer to this thing than to its neighbours: its place on the card and a little around it.
        box = np.s_[max(0, y - 8):y + cut.shape[0] + 7, max(0, x - 4):x + cut.shape[1] + 4]
        mine = alone(solid[box])
        rows, cols = np.nonzero(mine)
        inside = np.s_[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
        own, colour = mine[inside], page[box][inside].copy()
        # A dot with a pink shine at the rim takes the dark of the outline.
        # So does a darker spot of the card in a narrow gap: as much red as blue, and hardly any green.
        red, green, blue = np.moveaxis(colour, -1, 0)
        gap = (pink[box][inside] > 60) & (np.abs(red - blue) < 30) & (green < red * .45)
        colour[own & (gap | rim[box][inside] & (pink[box][inside] > 18))] = (46, 26, 24)
        keep(np.dstack([colour.astype(np.uint8), own * np.uint8(255)]), f'things/{kind}.png')
        print(kind, own.shape, 'instead of', cut.shape[:2])


def finish(home, name):
    painting = Painting(home, name)
    if painting.state['done'] < len(painting.plan):
        sys.exit(f'{name} is not finished: {painting.state["done"]} of {len(painting.plan)} tiles.')
    out = os.path.join(HERE, '..', 'painted')
    os.makedirs(out, exist_ok=True)
    picture = np.where((painting.painted[..., 3] > 0)[..., None], painting.painted, painting.layout)
    Image.fromarray(picture).save(os.path.join(out, f'{name}.png'), optimize=True)


def setup(home):
    from places import scene                     # places.py needs this file too
    for name in STAGES:
        if os.path.exists(os.path.join(HERE, '..', 'painted', f'{name}.png')):
            continue
        folder = os.path.join(home, 'work', name)
        os.makedirs(folder, exist_ok=True)
        if os.path.exists(os.path.join(folder, 'state.json')):
            print(f'{name} is being painted, so its stage stays as it is')
            continue
        Image.fromarray(scene(name, 'room')[0]).save(os.path.join(folder, 'layout.png'))
        print(name, len(Painting(home, name).plan), 'tiles')
    os.makedirs(os.path.join(home, 'jobs'), exist_ok=True)
    Image.open(os.path.join(HERE, '..', 'painted', 'style.png')).resize(BIG, Image.NEAREST).save(os.path.join(home, 'work', 'style.png'))
    script = os.path.join(os.path.abspath(home), 'next.py')
    shutil.copyfile(os.path.abspath(__file__), script)
    linux = os.environ.get('WSL_DISTRO_NAME')            # a browser session on Windows reaches this Python through WSL
    command = f'MSYS_NO_PATHCONV=1 wsl -d {linux} -- "{sys.executable}" "{script}"' if linux else f'"{sys.executable}" "{script}"'
    with open(os.path.join(HERE, 'painting-jobs.md'), encoding='utf-8') as f, open(os.path.join(home, 'CLAUDE.md'), 'w', encoding='utf-8') as out:
        out.write(f.read().replace('COMMAND', command))
    if not os.path.exists(os.path.join(home, 'log.md')):
        with open(os.path.join(home, 'log.md'), 'w') as f:
            f.write('# Log\n')


def main(args):
    if args[:1] == ['setup'] and len(args) == 2:
        return setup(args[1])
    if args[:1] == ['card'] and len(args) == 3 and args[1] in STAGES:
        return card(*args[1:])
    if args[:1] == ['whole'] and len(args) == 3 and args[1] in STAGES:
        return whole(*args[1:])
    if args[:1] == ['things'] and len(args) in (3, 4) and args[1] in STAGES:
        return things(args[1], args[2], int(args[3]) if args[3:] else 1)
    if args[:1] == ['finish'] and len(args) == 3 and args[2] in STAGES:
        return finish(*args[1:])
    if not os.path.isdir(os.path.join(HERE, 'work')) or args and args[0] not in STAGES:
        sys.exit(__doc__)
    begun = [n for n in STAGES if os.path.exists(os.path.join(HERE, 'work', n, 'state.json'))]
    for name in list(dict.fromkeys(begun + args)):
        said = Painting(HERE, name).step()
        if said:
            return print(said)
        print(f'{name} is finished: work/{name}/so-far-large.png')
    print('Nothing left to do. Tell the user, and start another stage only when they name it:', ', '.join(n for n in STAGES if n not in begun + args) or 'none left')


if __name__ == '__main__':
    main(sys.argv[1:])
