from math import pi

import pybullet as p

from scripts.shapes.physics_mesh import PhysicsMesh
from scripts.shapes.sphere import round_vertices


class Capsule(PhysicsMesh):
    """Y-up capsule. Total length is height + 2 * radius."""

    def __init__(self, ctx, shader=None, tex=None, *, position=(0, 0, -5),
                 radius=0.5, height=1.0, mass=1.0, orientation=(0, 0, 0, 1), client_id=0):
        if radius <= 0 or height <= 0:
            raise ValueError("Radius and cylinder height must be positive")
        # Bullet builds capsules along Z. Rotate only the collider into local Y.
        collision = dict(shapeType=p.GEOM_CAPSULE, radius=radius, height=height,
                         collisionFrameOrientation=p.getQuaternionFromEuler((-pi / 2, 0, 0)))
        super().__init__(
            ctx, shader, tex, vertices=round_vertices(radius, height), collision=collision,
            position=position, orientation=orientation, mass=mass, client_id=client_id
        )
