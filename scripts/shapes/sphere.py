from array import array
from math import cos, pi, sin, tau

import pybullet as p

from scripts.shapes.physics_mesh import PhysicsMesh


def round_vertices(radius, height=0):
    """Join two hemispheres, optionally separated by a cylindrical section."""
    segments = 32
    steps = 8
    rows = []
    for sign in (-1, 1):
        for i in range(steps + 1):
            if sign == 1 and i == 0 and height == 0:
                continue
            latitude = (i - steps if sign == -1 else i) * pi / (2 * steps)
            offset = sign * height / 2
            y = offset + radius * sin(latitude)
            v = 0.5 + (offset + radius * latitude) / (height + pi * radius)
            row = []
            for j in range(segments + 1):
                u = j / segments
                x = cos(latitude) * sin(tau * u)
                z = cos(latitude) * cos(tau * u)
                row.append((u, v, x, sin(latitude), z, radius * x, y, radius * z))
            rows.append(row)

    vertices = array('f')
    for i, (low, high) in enumerate(zip(rows, rows[1:])):
        for j in range(segments):
            if i > 0:
                vertices.extend(low[j] + low[j + 1] + high[j])
            if i < len(rows) - 2:
                vertices.extend(high[j] + low[j + 1] + high[j + 1])
    return vertices


class Sphere(PhysicsMesh):
    def __init__(self, ctx, shader=None, tex=None, *, position=(0, 0, -5),
                 radius=0.5, mass=1.0, orientation=(0, 0, 0, 1), client_id=0):
        if radius <= 0:
            raise ValueError("Radius must be positive")
        super().__init__(
            ctx, shader, tex, vertices=round_vertices(radius),
            collision=dict(shapeType=p.GEOM_SPHERE, radius=radius),
            position=position, orientation=orientation, mass=mass, client_id=client_id
        )
