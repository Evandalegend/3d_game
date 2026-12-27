import math

import glm
import pybullet as p


class Player:
    """Physics capsule that carries the camera.

    Nothing holds the body in place. Legs push it around and muscles keep it
    upright, both with limited strength, so a strong enough hit wins.
    """

    def __init__(self, feet, client_id=0, radius=0.3, height=1.7, eye_height=1.5, mass=3.0):
        self.client_id = client_id
        self.mass = mass
        self.speed = 4.0
        self.jump_speed = 5.0
        # How fast the legs can change your speed, in units/s per second.
        # Higher feels snappier, lower gets knocked further.
        self.ground_accel = 15.0
        self.air_accel = 8.0
        # How fast the muscles can change your spin, in radians/s per second.
        # Higher is harder to knock over.
        self.balance_accel = 12.0
        self.get_up_accel = 40.0
        # Past this lean the muscles give up and you go limp.
        self.fall_angle = math.radians(40)
        self.min_down_time = 1.5

        # Height of the ground at (x, z), to notice falling out of the world.
        self.ground_height = lambda x, z: -10.0
        self.riding = False
        self.down = False
        self.getting_up = False
        self.down_time = 0.0
        self.eye_offset = glm.vec3(0, eye_height - height / 2, 0)
        self.spawn = glm.vec3(*feet) + glm.vec3(0, height / 2, 0)
        # Solid cylinder of the same size.
        side = mass * (3 * radius ** 2 + height ** 2) / 12
        self.inertia = glm.vec3(side, mass * radius ** 2 / 2, side)

        # Bullet builds capsules along Z, so rotate the collider to stand up.
        shape = p.createCollisionShape(
            p.GEOM_CAPSULE, radius=radius, height=height - 2 * radius,
            collisionFrameOrientation=p.getQuaternionFromEuler((-math.pi / 2, 0, 0)),
            physicsClientId=client_id
        )
        self.body_id = p.createMultiBody(
            baseMass=mass, baseCollisionShapeIndex=shape, basePosition=tuple(self.spawn),
            physicsClientId=client_id
        )
        p.changeDynamics(self.body_id, -1, localInertiaDiagonal=tuple(self.inertia),
                         linearDamping=0, angularDamping=0.3, physicsClientId=client_id)
        self._set_grip(False)

    def _set_grip(self, limp):
        # The legs do the gripping while standing. A limp body drags on the ground.
        p.changeDynamics(self.body_id, -1, lateralFriction=0.8 if limp else 0,
                         rollingFriction=0.02 if limp else 0, physicsClientId=self.client_id)

    @property
    def velocity(self):
        return glm.vec3(*p.getBaseVelocity(self.body_id, physicsClientId=self.client_id)[0])

    @property
    def spin(self):
        return glm.vec3(*p.getBaseVelocity(self.body_id, physicsClientId=self.client_id)[1])

    @property
    def position(self):
        return glm.vec3(*p.getBasePositionAndOrientation(
            self.body_id, physicsClientId=self.client_id)[0])

    @property
    def orientation(self):
        x, y, z, w = p.getBasePositionAndOrientation(
            self.body_id, physicsClientId=self.client_id)[1]
        return glm.quat(w, x, y, z)

    @property
    def lean(self):
        """Angle away from upright, in radians."""
        up = self.orientation * glm.vec3(0, 1, 0)
        return math.acos(glm.clamp(up.y, -1, 1))

    @property
    def on_ground(self):
        """True when touching a surface that faces mostly upwards."""
        contacts = p.getContactPoints(bodyA=self.body_id, physicsClientId=self.client_id)
        return any(c[7][1] > 0.5 and c[8] < 0.01 for c in contacts)

    def update(self, direction, jump, dt):
        """Push the body with forces. Call before every physics step."""
        if self.position.y < self.ground_height(self.position.x, self.position.z) - 10:
            self.respawn()

        if self.down:
            self.down_time += dt
            settled = glm.length(self.velocity) < 0.5 and glm.length(self.spin) < 1
            ready = self.down_time > self.min_down_time and (settled or self.down_time > 4)
            if ready and self.on_ground:
                self.down = False
                self.getting_up = True
        elif self.getting_up:
            self._balance(self.get_up_accel, dt)
            if self.lean < math.radians(10):
                self.getting_up = False
                self._set_grip(False)
        elif self.lean > self.fall_angle:
            self.down = True
            self.down_time = 0.0
            self._set_grip(True)
        else:
            self._balance(self.balance_accel, dt)
            self._walk(direction, jump, dt)

    def _balance(self, strength, dt):
        """Twist the body back towards upright, as hard as the muscles allow."""
        orientation = self.orientation
        back = glm.conjugate(orientation)
        if back.w < 0:
            back = -back  # the short way round
        axis = glm.vec3(back.x, back.y, back.z)
        length = glm.length(axis)
        target = glm.vec3(0)
        if length > 1e-6:
            angle = 2 * math.atan2(length, back.w)
            # Slow down in time to stop at upright.
            target = axis / length * min(10 * angle, math.sqrt(strength * angle), 4)

        change = target - self.spin
        if glm.length(change) > strength * dt:
            change = glm.normalize(change) * strength * dt
        # Torque = inertia * change in spin, using the body's own axes.
        torque = orientation * (self.inertia * (glm.conjugate(orientation) * change)) / dt
        self._twist(torque)

    def _walk(self, direction, jump, dt):
        """Push towards the walking speed, as hard as the legs allow."""
        velocity = self.velocity
        grounded = self.on_ground
        change = direction * self.speed - glm.vec3(velocity.x, 0, velocity.z)
        limit = (self.ground_accel if grounded else self.air_accel) * dt
        if glm.length(change) > limit:
            change = glm.normalize(change) * limit
        if jump and grounded:
            change.y = max(self.jump_speed - velocity.y, 0)
        self._push(change * self.mass / dt, self.position)

    def _push(self, force, point):
        p.applyExternalForce(self.body_id, -1, tuple(force), tuple(point),
                             p.WORLD_FRAME, physicsClientId=self.client_id)

    def _twist(self, torque):
        p.applyExternalTorque(self.body_id, -1, tuple(torque), p.WORLD_FRAME,
                              physicsClientId=self.client_id)

    def shove(self, direction, dt, impulse=5.0):
        """Push the head for one physics step."""
        self._push(glm.normalize(direction) * impulse / dt, self.eye())

    def get_in(self):
        """Stop touching things while sitting in a car."""
        self.riding = True
        self.down = self.getting_up = False
        self._set_grip(False)
        p.setCollisionFilterGroupMask(self.body_id, -1, 0, 0, physicsClientId=self.client_id)

    def sit(self, seat):
        """Keep the body in the seat. Call before every physics step."""
        p.resetBasePositionAndOrientation(self.body_id, tuple(seat), (0, 0, 0, 1),
                                          physicsClientId=self.client_id)

    def get_out(self, position, velocity):
        """Step out, keeping the car's speed."""
        self.riding = False
        p.setCollisionFilterGroupMask(self.body_id, -1, 1, -1, physicsClientId=self.client_id)
        p.resetBasePositionAndOrientation(self.body_id, tuple(position), (0, 0, 0, 1),
                                          physicsClientId=self.client_id)
        p.resetBaseVelocity(self.body_id, tuple(velocity), (0, 0, 0), physicsClientId=self.client_id)

    def respawn(self):
        self.down = self.getting_up = False
        self._set_grip(False)
        # This also resets the velocity to zero.
        p.resetBasePositionAndOrientation(self.body_id, tuple(self.spawn), (0, 0, 0, 1),
                                          physicsClientId=self.client_id)

    def eye(self, ahead=0.0):
        """Eye position, predicted a fraction of a step ahead for smooth motion."""
        return self.position + self.orientation * self.eye_offset + self.velocity * ahead
