import glm
import pybullet as p
import pygame

from scripts.const import TEXTURE_DIR
from scripts.moderngl_utils import OBJModel, create_shader, pg2tx


class PhysicsMesh:
    """Draw a textured mesh at its PyBullet body's current pose."""

    def __init__(self, ctx, shader, tex, *, vertices, collision, position,
                 orientation, mass, client_id, scale=1.0):
        if mass < 0:
            raise ValueError("Mass must be nonnegative")
        self.client_id = client_id
        self.scale = glm.scale(glm.vec3(scale))
        if shader is None:
            shader = create_shader(ctx, 'default')
        if tex is None:
            tex = pg2tx(ctx, pygame.image.load(TEXTURE_DIR / 'cat.png').convert())

        self.shader = shader
        self.tex = tex
        self.buffer = ctx.buffer(vertices)
        # Distance from the center to the furthest corner.
        self.reach = scale * max(glm.length(glm.vec3(*vertices[i + 5:i + 8]))
                                 for i in range(0, len(vertices), 8))
        vao = ctx.vertex_array(shader, [
            (self.buffer, '2f 3f 3f', 'vert_uv', 'vert_norm', 'vert_pos')
        ])
        self.model = OBJModel(ctx, None, shader)
        self.model.objects[type(self).__name__.lower()] = (vao, tex)

        shape = p.createCollisionShape(
            physicsClientId=client_id, **collision
        )
        self.body_id = p.createMultiBody(
            baseMass=mass, baseCollisionShapeIndex=shape, basePosition=position,
            baseOrientation=orientation, physicsClientId=client_id
        )

    @property
    def transform(self):
        pos, (x, y, z, w) = p.getBasePositionAndOrientation(
            self.body_id, physicsClientId=self.client_id
        )
        rotation = glm.mat4_cast(glm.quat(w, x, y, z))
        return glm.translate(glm.vec3(*pos)) * rotation * self.scale

    def render(self, light, camera_matrix):
        self.model.render(self.transform, camera_matrix, light)
