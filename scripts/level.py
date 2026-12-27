import math

import pybullet as p

from scripts.shapes import Cube

# (x, z, size, turn in degrees, height of the bottom above the ground)
# A jump reaches about 1.28 units, so keep each step up below that.
FIXED_BOXES = (
    # Steps up to a tall box
    (7, -4, 1, 0, 0),
    (8.5, -4, 2, 0, 0),
    (11, -4, 3, 0, 0),
    # Scattered boxes to walk around and hop between
    (-6.5, -3, 1, 20, 0),
    (-8.5, -5, 1, -15, 0),
    (-8.5, -8, 1, 40, 0),
    (-10.5, -8, 2, 10, 0),
    (5, 6, 1, 30, 0),
    (-4, 6, 0.6, 0, 0),
)
LOOSE_BOXES = (
    # A small pyramid to knock over
    (-0.55, -11, 1, 0, 0),
    (0.55, -11, 1, 0, 0),
    (0, -11, 1, 0, 1),
    (6, 1, 0.8, 15, 0),
    (-6, 2, 0.8, -25, 0),
)


def make_boxes(ctx, ground, **shared):
    """Build the level's boxes on a floor at height `ground`."""
    boxes = []
    for layout, density in ((FIXED_BOXES, 0), (LOOSE_BOXES, 1)):
        for x, z, size, turn, lift in layout:
            boxes.append(Cube(
                ctx, position=(x, ground + lift + size / 2, z), size=size,
                mass=density * size ** 3,
                orientation=p.getQuaternionFromEuler((0, math.radians(turn), 0)), **shared
            ))
    return boxes
