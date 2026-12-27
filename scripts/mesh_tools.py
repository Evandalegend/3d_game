"""Build simple untextured meshes in the game's vertex format (uv, normal, position)."""
import math

import glm
import pygame

from scripts.moderngl_utils import pg2tx

# Every color used by generated meshes. A vertex picks one through its UV.
PALETTE = {
    'bark': (112, 74, 48), 'leaf': (58, 128, 62), 'leaf_light': (92, 160, 70),
    'rail': (176, 184, 192), 'post': (104, 110, 120),
    'paint': (206, 58, 48), 'glass': (70, 110, 140), 'tyre': (42, 42, 48),
    'rim': (190, 190, 196), 'lamp': (250, 236, 170), 'brake': (150, 20, 24),
    'inside': (74, 72, 80), 'trim': (48, 47, 54),
}


def palette_texture(ctx):
    surface = pygame.Surface((len(PALETTE), 1)).convert()
    for i, color in enumerate(PALETTE.values()):
        surface.set_at((i, 0), color)
    return pg2tx(ctx, surface)


def color_uv(name):
    return (list(PALETTE).index(name) + 0.5) / len(PALETTE), 0.5


def polygon(out, color, points):
    """Add a flat convex polygon, counter-clockwise seen from outside."""
    uv = color_uv(color)
    points = [glm.vec3(point) for point in points]
    normal = tuple(glm.normalize(glm.cross(points[1] - points[0], points[2] - points[0])))
    for i in range(1, len(points) - 1):
        for point in (points[0], points[i], points[i + 1]):
            out.extend((*uv, *normal, *point))


def prism(out, color, bottom, top):
    """Join two rings of points, counter-clockwise seen from above, and cap them."""
    count = len(bottom)
    for i in range(count):
        j = (i + 1) % count
        polygon(out, color, (bottom[i], bottom[j], top[j], top[i]))
    polygon(out, color, top)
    polygon(out, color, bottom[::-1])


def box(out, color, low, high, inset=0.0):
    """Axis-aligned box. `inset` shrinks the front and back of the top."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    prism(out, color,
          [(x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)],
          [(x0, y1, z1 - inset), (x1, y1, z1 - inset), (x1, y1, z0 + inset), (x0, y1, z0 + inset)])


def ring(radius, y, sides):
    return [(radius * math.sin(math.tau * i / sides), y, radius * math.cos(math.tau * i / sides))
            for i in range(sides)]
