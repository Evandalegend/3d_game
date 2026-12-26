from array import array

import glm
import pybullet as p

from scripts.shapes.physics_mesh import PhysicsMesh


def _vertices():
    """Build a unit cube with outward winding and one texture per face."""
    vertices = array('f')
    for normal in ((1, 0, 0), (-1, 0, 0), (0, 1, 0),
                   (0, -1, 0), (0, 0, 1), (0, 0, -1)):
        n = glm.vec3(*normal)
        up = glm.vec3(0, 1, 0) if not n.y else glm.vec3(0, 0, -n.y)
        right = glm.cross(up, n)
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)):
            pos = n * 0.5 + right * (u - 0.5) + up * (v - 0.5)
            vertices.extend((u, v, *normal, *pos))
    return vertices


class Cube(PhysicsMesh):
    """Requires a connected PyBullet world. Use mass=0 for a static cube."""

    def __init__(self, ctx, shader=None, tex=None, *, position=(0, 0, -5),
                 size=1.0, mass=1.0, orientation=(0, 0, 0, 1), client_id=0):
        if size <= 0 or mass < 0:
            raise ValueError("Size must be positive and mass must be nonnegative")
        super().__init__(
            ctx, shader, tex, vertices=_vertices(), scale=size,
            collision=dict(shapeType=p.GEOM_BOX, halfExtents=[size / 2] * 3),
            position=position, orientation=orientation, mass=mass, client_id=client_id
        )
