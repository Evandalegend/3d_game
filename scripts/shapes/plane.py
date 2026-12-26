from array import array

import pybullet as p

from scripts.shapes.physics_mesh import PhysicsMesh


class Plane(PhysicsMesh):
    """Static square floor. Position is the center of the top surface."""

    def __init__(self, ctx, shader=None, tex=None, *, position=(0, 0, -5),
                 size=2.0, orientation=(0, 0, 0, 1), client_id=0):
        if size <= 0:
            raise ValueError("Size must be positive")
        vertices = array('f')
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)):
            vertices.extend((u, v, 0, 1, 0, (u - 0.5) * size, 0, (0.5 - v) * size))
        # Offset the thin box locally so its top stays flush even when tilted.
        collision = dict(shapeType=p.GEOM_BOX, halfExtents=(size / 2, 0.05, size / 2),
                         collisionFramePosition=(0, -0.05, 0))
        super().__init__(ctx, shader, tex, vertices=vertices, collision=collision,
                         position=position, orientation=orientation, mass=0, client_id=client_id)
