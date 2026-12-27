import math
from array import array

import glm
import pybullet as p

from scripts.lights import PointLight
from scripts.mesh_tools import box, polygon, prism

CAR_GROUP = 64  # collision group that the car's own rays look through


class Part:
    """A mesh that can be drawn and cast shadows, placed by `transform`."""

    def __init__(self, ctx, shader, palette, vertices):
        self.shader = shader
        self.palette = palette
        self.buffer = ctx.buffer(vertices)
        self.vao = ctx.vertex_array(shader, [(self.buffer, '2f 3f 3f', 'vert_uv', 'vert_norm', 'vert_pos')])
        self.transform = glm.mat4()
        self.reach = 3.0

    def render(self, light, camera_matrix):
        self.shader['transform'].write(self.transform.to_bytes())
        self.shader['camera_matrix'].write(camera_matrix.to_bytes())
        self.shader['light'] = tuple(light)
        self.shader['tex'] = 0
        self.palette.use(0)
        self.vao.render()


class Wheel:
    def __init__(self, mount, steers, part):
        self.mount = glm.vec3(mount)  # top of the suspension, in car space
        self.steers = steers
        self.part = part
        self.length = 0.0  # suspension length right now
        self.grounded = False
        self.roll = 0.0
        self.roll_speed = 0.0


class Car:
    """Raycast car: one rigid body held up by a ray at each wheel.

    Every wheel casts a ray down. Where it hits, the wheel pushes the body up
    like a spring, grips sideways and drives or brakes. All forces are applied
    at that point, so leaning, sliding and rolling over come from the physics.
    """

    MASS = 30.0
    RADIUS = 0.36
    REST = 0.45  # suspension length with no weight on it
    SPRING = 550.0
    DAMPING = 70.0
    # Most a tyre can hold in a corner, relative to the weight on it. The back
    # holds best off the throttle, so letting go of W straightens a slide.
    # From about 1.4 at the front the car rolls over instead of sliding.
    FRONT_GRIP = 1.3
    BACK_GRIP = 1.5
    HANDBRAKE_GRIP = 0.6  # how much of its grip a locked back tyre keeps
    POWER_GRIP = 0.8  # how much of it the back keeps while you hold the throttle
    SLIDE_GRIP = 0.9  # how much of it the back keeps once it's sliding
    STEER_ANGLE = 0.75  # furthest the front wheels turn, in radians
    STEER_SPEED = 3.0  # how fast they turn, in radians per second
    ENGINE = 75.0  # force per wheel
    BRAKE = 180.0
    TOP_SPEED = 32.0
    REVERSE_SPEED = 9.0
    DRAG = 0.06
    EYE = glm.vec3(-0.35, 0.92, 0.05)  # driver's head, in car space
    LAMPS = glm.vec3(-0.62, 0.23, -2.1), glm.vec3(0.62, 0.23, -2.1)
    STEERING_WHEEL = glm.vec3(-0.35, 0.67, -0.42)

    def __init__(self, ctx, shader, palette, client, position, yaw=0.0):
        self.client = client
        # The weight sits low, as the shapes are placed above the body's center.
        shape = p.createCollisionShapeArray(
            shapeTypes=[p.GEOM_BOX] * 3,  # bumpers, bonnet and cabin
            halfExtents=[(0.9, 0.15, 2.0), (0.9, 0.1, 1.7), (0.7, 0.33, 0.85)],
            collisionFramePositions=[(0, 0.1, 0), (0, 0.35, 0), (0, 0.78, 0.2)], physicsClientId=client)
        turn = glm.angleAxis(yaw, glm.vec3(0, 1, 0))
        self.body_id = p.createMultiBody(
            self.MASS, shape, basePosition=position, baseOrientation=(turn.x, turn.y, turn.z, turn.w),
            physicsClientId=client)
        # Inertia of a solid box around the low center.
        w, h, l = 1.8, 0.9, 4.0
        inertia = [self.MASS / 12 * k for k in (h * h + l * l, w * w + l * l, w * w + h * h)]
        p.changeDynamics(self.body_id, -1, localInertiaDiagonal=inertia, lateralFriction=0.4,
                         linearDamping=0, angularDamping=0.05, physicsClientId=client)
        p.setCollisionFilterGroupMask(self.body_id, -1, CAR_GROUP, -1, physicsClientId=client)

        self.steer = 0.0
        self.body = Part(ctx, shader, palette, self._body_mesh())
        wheel_mesh = self._wheel_mesh()
        self.wheels = [Wheel((x, 0.15, z), z < 0, Part(ctx, shader, palette, wheel_mesh))
                       for z in (-1.3, 1.3) for x in (-0.85, 0.85)]
        self.steering_wheel = Part(ctx, shader, palette, self._steering_wheel_mesh())
        self.parts = [self.body, self.steering_wheel] + [wheel.part for wheel in self.wheels]
        self.headlights = [PointLight((0, 0, 0), color=(1.0, 0.93, 0.75), radius=60, intensity=1.0,
                                      aim=(0, 0, -1), spread=38, on=False) for _ in self.LAMPS]
        self.place()

    @staticmethod
    def _body_mesh():
        out = array('f')
        box(out, 'paint', (-0.9, -0.05, -2.0), (0.9, 0.45, 2.0), inset=0.08)
        box(out, 'glass', (-0.75, 0.45, -0.9), (0.75, 1.12, 1.2), inset=0.35)
        box(out, 'paint', (-0.75, 1.12, -0.55), (0.75, 1.18, 0.85))
        for side in (-1, 1):
            x = 0.62 * side
            box(out, 'lamp', (x - 0.18, 0.15, -2.04), (x + 0.18, 0.32, -1.9))
            box(out, 'brake', (x - 0.18, 0.15, 1.9), (x + 0.18, 0.32, 2.04))
            # Windscreen pillars, seen from the driver's seat.
            x0, x1 = sorted((0.74 * side, 0.68 * side))
            prism(out, 'inside', [(x0, 0.45, -0.82), (x1, 0.45, -0.82), (x1, 0.45, -0.88), (x0, 0.45, -0.88)],
                  [(x0, 1.12, -0.48), (x1, 1.12, -0.48), (x1, 1.12, -0.54), (x0, 1.12, -0.54)])
        # The windows can only be seen from outside, which hides all this.
        box(out, 'inside', (-0.74, 0.45, -0.85), (0.74, 0.46, 1.15))
        box(out, 'trim', (-0.72, 0.46, -0.84), (0.72, 0.56, -0.5), inset=0.03)
        return out

    @staticmethod
    def _steering_wheel_mesh():
        """Flat ring facing +z with a bar across it."""
        out = array('f')
        sides, thick = 12, 0.015

        def ring(radius, z):
            return [(radius * math.cos(math.tau * i / sides), radius * math.sin(math.tau * i / sides), z)
                    for i in range(sides)]

        for i in range(sides):
            j = (i + 1) % sides
            front, back = [ring(r, thick) for r in (0.13, 0.17)], [ring(r, -thick) for r in (0.13, 0.17)]
            polygon(out, 'tyre', (front[0][i], front[1][i], front[1][j], front[0][j]))
            polygon(out, 'tyre', (back[0][j], back[1][j], back[1][i], back[0][i]))
            polygon(out, 'tyre', (front[1][i], back[1][i], back[1][j], front[1][j]))
            polygon(out, 'tyre', (front[0][j], back[0][j], back[0][i], front[0][i]))
        box(out, 'tyre', (-0.14, -0.02, -0.01), (0.14, 0.02, 0.01))
        box(out, 'rim', (-0.03, -0.03, -0.01), (0.03, 0.03, 0.02))
        return out

    @classmethod
    def _wheel_mesh(cls):
        """Cylinder along x with a square hub, so you can see it turn."""
        out = array('f')
        sides = 12

        def rim(x):
            return [(x, cls.RADIUS * math.cos(math.tau * i / sides), cls.RADIUS * math.sin(math.tau * i / sides))
                    for i in range(sides)]

        prism(out, 'tyre', rim(-0.13), rim(0.13))
        for side in (-1, 1):
            hub = [(0.14 * side, a, b) for a, b in ((0.17, 0), (0, 0.17), (-0.17, 0), (0, -0.17))]
            polygon(out, 'rim', hub[::side])
        return out

    @property
    def position(self):
        return glm.vec3(*p.getBasePositionAndOrientation(self.body_id, physicsClientId=self.client)[0])

    @property
    def orientation(self):
        x, y, z, w = p.getBasePositionAndOrientation(self.body_id, physicsClientId=self.client)[1]
        return glm.quat(w, x, y, z)

    @property
    def velocity(self):
        return glm.vec3(*p.getBaseVelocity(self.body_id, physicsClientId=self.client)[0])

    @property
    def forward(self):
        return self.orientation * glm.vec3(0, 0, -1)

    @property
    def heading(self):
        forward = self.forward
        return math.atan2(-forward.x, -forward.z)

    @property
    def speed(self):
        return glm.dot(self.velocity, self.forward)

    def update(self, throttle, steering, handbrake, dt):
        """Apply every wheel's forces. Call before every physics step.

        throttle: 1 forward, -1 brake then reverse. steering: 1 left, -1 right.
        """
        position, turn = self.position, self.orientation
        linear, angular = (glm.vec3(*v) for v in p.getBaseVelocity(self.body_id, physicsClientId=self.client))
        up = turn * glm.vec3(0, 1, 0)
        speed = glm.dot(linear, turn * glm.vec3(0, 0, -1))

        # The wheels take a moment to turn, but always turn as far as you ask.
        target = steering * self.STEER_ANGLE
        self.steer += glm.clamp(target - self.steer, -self.STEER_SPEED * dt, self.STEER_SPEED * dt)

        reach = self.REST + self.RADIUS
        mounts = [position + turn * wheel.mount for wheel in self.wheels]
        hits = p.rayTestBatch([tuple(m) for m in mounts], [tuple(m - up * reach) for m in mounts],
                              collisionFilterMask=~CAR_GROUP, physicsClientId=self.client)

        share = self.MASS / 4  # the weight one wheel has to move
        for wheel, mount, (hit_body, hit_link, fraction, point, normal) in zip(self.wheels, mounts, hits):
            wheel.grounded = hit_body >= 0
            if not wheel.grounded:
                wheel.length = self.REST
                wheel.roll += wheel.roll_speed * dt
                continue
            wheel.length = fraction * reach - self.RADIUS
            point, normal = glm.vec3(*point), glm.vec3(*normal)
            if glm.dot(normal, up) < 0:
                normal = -normal
            velocity = linear + glm.cross(angular, point - position)

            # Suspension: a spring with a damper that can only push.
            squash = self.REST - wheel.length
            load = max(self.SPRING * squash - self.DAMPING * glm.dot(velocity, normal), 0)

            # Tyre directions, flat against the ground.
            angle = self.steer if wheel.steers else 0.0
            ahead = turn * glm.vec3(-math.sin(angle), 0, -math.cos(angle))
            side = glm.cross(ahead, normal)
            if glm.length(side) < 1e-3:
                continue
            side = glm.normalize(side)
            ahead = glm.cross(normal, side)
            rolling, sliding = glm.dot(velocity, ahead), glm.dot(velocity, side)

            stop = -rolling * share / dt * 0.5  # force that would stop this wheel
            locked = handbrake and not wheel.steers
            if locked:
                drive = glm.clamp(stop, -2 * self.BRAKE, 2 * self.BRAKE)
            elif throttle * speed < -0.5:
                drive = glm.clamp(stop, -self.BRAKE, self.BRAKE)
            elif throttle:
                limit = self.TOP_SPEED if throttle > 0 else self.REVERSE_SPEED
                drive = throttle * self.ENGINE * max(1 - abs(speed) / limit, 0)
            else:
                drive = glm.clamp(stop, -6, 6)  # rolling resistance

            # The engine always has its full power. Only cornering and brakes can
            # run out of grip, each on its own, and then the tyre slides.
            grip = (self.FRONT_GRIP if wheel.steers else self.BACK_GRIP) * load
            if not wheel.steers:
                # Power loosens the back, and so does sliding: fully by 20 degrees.
                if throttle > 0 and not locked:
                    grip *= self.POWER_GRIP
                slip = math.degrees(math.atan2(abs(sliding), max(abs(rolling), 2)))
                grip *= glm.mix(1, self.SLIDE_GRIP, glm.clamp((slip - 8) / 12, 0, 1))
            corner = -sliding * share / dt * 0.4
            if locked:
                force = ahead * drive + side * corner
                most = grip * self.HANDBRAKE_GRIP
                if glm.length(force) > most:
                    force *= most / glm.length(force)
            else:
                if not throttle or throttle * speed < -0.5:
                    drive = glm.clamp(drive, -grip, grip)
                corner = glm.clamp(corner, -grip, grip)
                # Turned wheels would also drag the car back, so leave that out.
                across = glm.normalize(glm.cross(turn * glm.vec3(0, 0, -1), normal))
                force = ahead * drive + across * corner
            force += normal * load

            p.applyExternalForce(self.body_id, -1, tuple(force), tuple(point), p.WORLD_FRAME,
                                 physicsClientId=self.client)
            # Push back on loose things under the wheel.
            if p.getDynamicsInfo(hit_body, hit_link, physicsClientId=self.client)[0] > 0:
                p.applyExternalForce(hit_body, hit_link, tuple(-force), tuple(point), p.WORLD_FRAME,
                                     physicsClientId=self.client)

            wheel.roll_speed = 0 if locked else rolling / self.RADIUS
            wheel.roll = (wheel.roll + wheel.roll_speed * dt) % math.tau

        drag = -linear * glm.length(linear) * self.DRAG
        p.applyExternalForce(self.body_id, -1, tuple(drag), tuple(position), p.WORLD_FRAME,
                             physicsClientId=self.client)

    def flip(self):
        """Put the car back on its wheels."""
        turn = glm.angleAxis(self.heading, glm.vec3(0, 1, 0))
        p.resetBasePositionAndOrientation(self.body_id, tuple(self.position + glm.vec3(0, 1.2, 0)),
                                          (turn.x, turn.y, turn.z, turn.w), physicsClientId=self.client)

    def place(self, ahead=0.0):
        """Move the drawn parts to the body, predicted a fraction of a step ahead."""
        base = glm.translate(self.position + self.velocity * ahead) * glm.mat4_cast(self.orientation)
        self.body.transform = base
        # Lean the steering wheel back and turn it further than the tyres.
        self.steering_wheel.transform = (base * glm.translate(self.STEERING_WHEEL)
                                         * glm.rotate(-0.4, glm.vec3(1, 0, 0))
                                         * glm.rotate(self.steer * 3, glm.vec3(0, 0, 1)))
        aim = tuple(self.orientation * glm.normalize(glm.vec3(0, -0.05, -1)))
        for light, lamp in zip(self.headlights, self.LAMPS):
            light.position = tuple(base * lamp)
            light.aim = aim
        for wheel in self.wheels:
            offset = wheel.mount - glm.vec3(0, wheel.length, 0)
            steer = glm.rotate(self.steer if wheel.steers else 0.0, glm.vec3(0, 1, 0))
            wheel.part.transform = base * glm.translate(offset) * steer * glm.rotate(-wheel.roll, glm.vec3(1, 0, 0))

    def eye(self):
        """The driver's eyes, matching where the car was last drawn."""
        return self.body.transform * self.EYE

    def door(self):
        """A free spot next to the car to climb out at, or on the roof if both sides are blocked."""
        position, turn = self.position + glm.vec3(0, 0.4, 0), self.orientation
        for side in (-1, 1):
            spot = position + turn * glm.vec3(1.6 * side, 0, 0)
            spot.y = position.y
            hit = p.rayTestBatch([tuple(position)], [tuple(spot + (spot - position) * 0.3)],
                                 collisionFilterMask=~CAR_GROUP, physicsClientId=self.client)[0]
            if hit[0] < 0:
                return spot
        return position + glm.vec3(0, 1, 0)
