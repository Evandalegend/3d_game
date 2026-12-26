import math

import glm
import pybullet as p


class Player:
    """Upright physics capsule that walks, jumps and carries the camera."""

    def __init__(self, feet, client_id=0, radius=0.3, height=1.7, eye_height=1.5):
        self.client_id = client_id
        self.speed = 4.0
        self.jump_speed = 5.0
        self.eye_offset = glm.vec3(0, eye_height - height / 2, 0)
        self.spawn = glm.vec3(*feet) + glm.vec3(0, height / 2, 0)

        # Bullet builds capsules along Z, so rotate the collider to stand up.
        shape = p.createCollisionShape(
            p.GEOM_CAPSULE, radius=radius, height=height - 2 * radius,
            collisionFrameOrientation=p.getQuaternionFromEuler((-math.pi / 2, 0, 0)),
            physicsClientId=client_id
        )
        self.body_id = p.createMultiBody(
            baseMass=5, baseCollisionShapeIndex=shape, basePosition=tuple(self.spawn),
            physicsClientId=client_id
        )
        # Zero inertia stops it tipping over; zero friction stops it sticking to walls.
        p.changeDynamics(self.body_id, -1, localInertiaDiagonal=(0, 0, 0),
                         lateralFriction=0, linearDamping=0, physicsClientId=client_id)

    @property
    def velocity(self):
        return glm.vec3(*p.getBaseVelocity(self.body_id, physicsClientId=self.client_id)[0])

    @property
    def position(self):
        return glm.vec3(*p.getBasePositionAndOrientation(
            self.body_id, physicsClientId=self.client_id)[0])

    @property
    def on_ground(self):
        """True when touching a surface that faces mostly upwards."""
        contacts = p.getContactPoints(bodyA=self.body_id, physicsClientId=self.client_id)
        return any(c[7][1] > 0.5 and c[8] < 0.01 for c in contacts)

    def update(self, direction, jump):
        """Call before every physics step."""
        if self.position.y < -20:
            self.respawn()
        vertical = self.velocity.y
        if jump and self.on_ground:
            vertical = self.jump_speed
        p.resetBaseVelocity(
            self.body_id, (direction.x * self.speed, vertical, direction.z * self.speed),
            (0, 0, 0), physicsClientId=self.client_id
        )

    def respawn(self):
        # This also resets the velocity to zero.
        p.resetBasePositionAndOrientation(self.body_id, tuple(self.spawn), (0, 0, 0, 1),
                                          physicsClientId=self.client_id)

    def eye(self, ahead=0.0):
        """Eye position, predicted a fraction of a step ahead for smooth motion."""
        return self.position + self.eye_offset + self.velocity * ahead
