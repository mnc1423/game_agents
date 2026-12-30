"""Make the walking and sitting pictures from the standing ones. Needs Pillow: python art/animate.py

Run it again after changing a drawing in art/characters. It overwrites NAME-walk-1 to -4 and NAME-sit.
"""
from pathlib import Path

from PIL import Image

HERE = Path(__file__).with_name("characters")
SIDE = 3
# Where each leg is, as (first row, last row, first column, last column). "gap" is what shows where a leg was, down to row "hem".
# "loose" parts swing against the step. "fold" is the rows a seated figure loses, except in the "whole" columns.
FIGURES = {
    "wizard": dict(size=(34, 59), legs=[[(43, 48, 11, 14), (49, 59, 9, 14)], [(43, 48, 20, 23), (49, 59, 20, 27)]],
                   gap=(6, 52, 58), hem=48, loose=[(44, 52, 0, 5), (44, 52, 28, 34)], fold=(46, 53)),
    "knight": dict(size=(51, 60), legs=[[(48, 55, 13, 21), (56, 60, 10, 20)], [(48, 60, 26, 37)]],
                   gap=(20, 17, 30), hem=51, loose=[(46, 56, 0, 9)], fold=(49, 55), whole=[(0, 11), (36, 51)]),
    "cleric": dict(size=(48, 58), legs=[[(56, 58, 13, 21)], [(56, 58, 26, 35)]],
                   gap=(24, 16, 32), hem=0, loose=[(46, 55, 0, 41)], fold=(42, 49)),
    "ranger": dict(size=(36, 47), legs=[[(39, 43, 9, 14), (44, 47, 8, 14)], [(39, 43, 21, 26), (44, 47, 21, 27)]],
                   gap=(20, 18, 30), hem=40, loose=[(34, 42, 0, 7)], fold=(39, 43)),
    "bandit": dict(legs=2),
}
# For each picture: how far the left and the right foot are forward and lifted, and how high the body is.
STEPS = [((2, 0), (-2, 0), 0), ((0, 0), (0, 3), 1), ((-2, 0), (2, 0), 0), ((0, 3), (0, 0), 1)]


def inside(boxes, x, y):
    return any(top <= y <= bottom and left <= x <= right for top, bottom, left, right in boxes)


def take(image, boxes):
    """Cut some parts out. Return them and what is left."""
    part, rest = Image.new("RGBA", image.size), image.copy()
    for y in range(image.height):
        for x in range(image.width):
            if inside(boxes, x, y):
                part.putpixel((x, y), image.getpixel((x, y)))
                rest.putpixel((x, y), (0, 0, 0, 0))
    return part, rest


def guess(image):
    """Legs of a figure without its own entry: the lowest quarter, split where it is emptiest."""
    left, top, right, bottom = image.getbbox()
    hip = bottom - (bottom-top)//4
    filled = {x: sum(image.getpixel((x, y))[3] > 0 for y in range(bottom-5, bottom)) for x in range(left+4, right-4)}
    feet = [x for x, n in filled.items() if n]
    middle = min(range(feet[0]+3, feet[-1]-2), key=lambda x: (filled[x], abs(x-(feet[0]+feet[-1])/2)))
    return dict(legs=[[(hip, bottom, feet[0]-3, middle-1)], [(hip, bottom, middle, feet[-1]+3)]], gap=(24, 20, 30), hem=hip+1, loose=[], fold=(hip+2, hip+7))


def walk(image, figure):
    legs, body = [], image
    for boxes in figure["legs"]:
        leg, body = take(body, boxes)
        legs.append(leg)
    pictures = []
    for number, (*feet, up) in enumerate(STEPS):
        page = Image.new("RGBA", (image.width+2*SIDE, image.height+1))
        # The dark under the hem, where a leg has moved away.
        for boxes in figure["legs"]:
            for top, bottom, left, right in boxes:
                for y in range(top, min(bottom, figure["hem"])+1):
                    for x in range(left, right+1):
                        if x < image.width and y < image.height and image.getpixel((x, y))[3]:
                            page.putpixel((x+SIDE, y+1-up), (*figure["gap"], 255))
        for leg, (forward, lift) in sorted(zip(legs, feet), key=lambda pair: -pair[1][1]):
            page.alpha_composite(leg, (SIDE+forward, 1-lift if lift else 1))
        torso = body
        if swing := [0, 1, 0, -1][number]:
            loose, torso = take(body, figure["loose"])
            moved = Image.new("RGBA", image.size)
            for top, bottom, left, right in figure["loose"]:
                for y in range(top, min(bottom, image.height-1)+1):
                    # Further down it swings further out.
                    shift = swing if y > (top+bottom)/2 else 0
                    for x in range(left, min(right, image.width-1)+1):
                        if 0 <= x+shift < image.width and loose.getpixel((x, y))[3]:
                            moved.putpixel((x+shift, y), loose.getpixel((x, y)))
            for y in range(image.height):
                # Close the seam between what swings and what does not.
                for x in range(1, image.width-1):
                    if body.getpixel((x, y))[3] and not torso.getpixel((x, y))[3] and not moved.getpixel((x, y))[3] and torso.getpixel((x+1, y))[3]:
                        moved.putpixel((x, y), body.getpixel((x, y)))
            page.alpha_composite(moved, (SIDE, 1-up))
        page.alpha_composite(torso, (SIDE, 1-up))
        pictures.append(page)
    return pictures


def sit(image, figure):
    """Shorter legs, with the feet forward and a little apart."""
    first, last = figure["fold"]
    lower = last-first+1
    page = Image.new("RGBA", (image.width+2*SIDE, image.height+1))
    page.alpha_composite(image.crop((0, 0, image.width, first)), (SIDE, 1+lower))
    legs, body = [], image
    for boxes in figure["legs"]:
        leg, body = take(body, boxes)
        legs.append(leg)
    for left, right in figure.get("whole", ()):
        # A sword or a cape reaches the ground instead of getting shorter.
        _, body = take(body, [(first, image.height, left, right)])
        page.alpha_composite(image.crop((left, first, right+1, image.height-lower)), (SIDE+left, 1+first+lower))
    under = body.crop((0, last+1, image.width, image.height))
    page.alpha_composite(under, (SIDE, last+2))
    for leg, apart in zip(legs, (-1, 1)):
        page.alpha_composite(leg.crop((0, last+1, image.width, image.height)), (SIDE+apart, last+2))
    return page


if __name__ == "__main__":
    for name, figure in FIGURES.items():
        file = HERE / f"{name}.png"
        image = Image.open(file).convert("RGBA")
        if figure.get("size", image.size) != image.size:
            print(f"{name}: the drawing has another size than expected, so its legs are guessed")
            figure = dict(legs=2)
        if figure["legs"] == 2:
            figure = guess(image)
        for number, page in enumerate(walk(image, figure), 1):
            page.save(HERE / f"{name}-walk-{number}.png")
        if name != "bandit":
            sit(image, figure).save(HERE / f"{name}-sit.png")
        print(name, "done")
