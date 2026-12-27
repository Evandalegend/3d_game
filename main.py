import math
from scripts.shadow_map import PointShadowMap, ShadowMap
from scripts.Camera import Camera
import moderngl
import glm
from scripts.const import PIXEL_SCALE, WIN_SIZE
from scripts.level import make_boxes
from scripts.lights import PointLight, PointLights
from scripts.pixel_screen import PixelScreen
from scripts.player import Player
from scripts.shapes import Capsule, Cube, Plane, Sphere
import pygame
import pybullet as p

class main:
    def __init__(self):
        pygame.display.init()
        self.screen = pygame.display.set_mode(WIN_SIZE,pygame.DOUBLEBUF | pygame.OPENGL)
        self.ctx = moderngl.create_context()
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.CULL_FACE)

        self.pixels = PixelScreen(self.ctx, WIN_SIZE, PIXEL_SCALE)
        self.camera = Camera()
        self.capture_mouse(True)

        self.clock = pygame.Clock()

        self.client = p.connect(p.DIRECT)
        p.setGravity(0, -9.81, 0, physicsClientId=self.client)
        self.step = 1 / 240
        p.setTimeStep(self.step, physicsClientId=self.client)

        self.plane = Plane(self.ctx, position=(0, -1.5, -5), size=40, tile=6, client_id=self.client)
        shared = dict(shader=self.plane.shader, tex=self.plane.tex, client_id=self.client)
        self.cube = Cube(self.ctx, position=(-1.6, 2, -5),
                         orientation=p.getQuaternionFromEuler((0, 0.5, 0)), **shared)
        self.sphere = Sphere(self.ctx, position=(0, 2, -5), radius=0.55, **shared)
        self.capsule = Capsule(self.ctx, position=(1.6, 2, -5), radius=0.4, height=1, **shared)
        self.boxes = make_boxes(self.ctx, ground=-1.5, **shared)
        self.bodies = (self.plane, self.cube, self.sphere, self.capsule, *self.boxes)
        self.player = Player(feet=(0, -1.5, 0), client_id=self.client)
        self.shadows = ShadowMap(self.ctx, self.bodies)
        self.point_shadows = PointShadowMap(self.ctx, self.bodies)
        self.lights = PointLights(self.ctx, self.plane.shader, [
            PointLight((-3, 0, -3.5), color=(1.0, 0.45, 0.15), radius=6, intensity=1.5),
            PointLight((3, 0, -3.5), color=(0.2, 0.45, 1.0), radius=6, intensity=1.5),
            PointLight((0, 0.5, -8), color=(0.3, 1.0, 0.4), radius=6, intensity=1.5),
        ])
        self.night = False
        self.sun_angle = 0.0
        self.rotate_sun = False

    def capture_mouse(self, captured):
        self.mouse_captured = captured
        pygame.event.set_grab(captured)
        pygame.mouse.set_visible(not captured)

    def launch_sphere(self, distance=5, speed=15):
        """Fire the sphere at the player from in front, to knock them over."""
        forward = self.camera.forward
        forward = glm.normalize(glm.vec3(forward.x, 0, forward.z))
        # Aim high, as the sphere drops on the way and should hit the upper body.
        start = self.player.position + forward * distance + glm.vec3(0, 0.8, 0)
        body = self.sphere.body_id
        p.resetBasePositionAndOrientation(body, tuple(start), (0, 0, 0, 1), physicsClientId=self.client)
        p.resetBaseVelocity(body, tuple(-forward * speed), (0, 0, 0), physicsClientId=self.client)

    def update(self):
        elapsed = 0.0
        try:
            while True:
                dt = min(self.clock.tick(60) / 1000, 0.25)
                elapsed += dt
                if self.rotate_sun:
                    self.sun_angle += dt * math.tau / 20
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                        self.rotate_sun = not self.rotate_sun
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_t:
                        self.launch_sphere()
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_g:
                        forward = self.camera.forward
                        self.player.shove(glm.vec3(forward.x, 0, forward.z), self.step)
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_n:
                        self.night = not self.night
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                        self.capture_mouse(False)
                    if event.type == pygame.MOUSEBUTTONDOWN:
                        self.capture_mouse(True)
                    if event.type == pygame.MOUSEMOTION and self.mouse_captured:
                        self.camera.look(*event.rel)
                    if event.type == pygame.QUIT:
                        return

                direction = self.camera.walk_direction()
                jump = self.camera.jumping
                while elapsed >= self.step:
                    self.player.update(direction, jump, self.step)
                    p.stepSimulation(physicsClientId=self.client)
                    elapsed -= self.step
                self.camera.pos = self.player.eye(elapsed)
                self.camera.tilt = self.player.orientation
                self.render()
        finally:
            p.disconnect(self.client)
            pygame.quit()

    def render(self):
        rotation = glm.rotate(self.sun_angle, glm.vec3(0, 1, 0))
        light = glm.normalize(glm.mat3(rotation) * glm.vec3(0.4, 1, 0.6))
        focus = glm.vec3(self.camera.pos.x, 0, self.camera.pos.z)
        self.shadows.render(light, self.plane.shader, focus)
        self.lights.upload()
        self.point_shadows.render(self.lights.lights, self.plane.shader)
        self.plane.shader['ambient'] = 0.08 if self.night else 0.4
        self.plane.shader['sun_strength'] = 0.0 if self.night else 0.8
        sky = 0.02 if self.night else 0.25
        self.pixels.use()
        self.ctx.clear(sky, sky, sky, 1.0)
        camera_matrix = self.camera.get_matrix
        for body in self.bodies:
            body.render(light, camera_matrix)
        self.lights.render(camera_matrix)
        self.pixels.show()
        pygame.display.flip()


if __name__ == "__main__":
    main().update()
