import math

import glm
import moderngl

from scripts.moderngl_utils import create_shader


def make_casters(ctx, shader, bodies):
    # Skip UVs and normals in the shared physics mesh buffers.
    return [(body, ctx.vertex_array(shader, [(body.buffer, '20x 3f', 'vert_pos')]))
            for body in bodies]


def make_depth_target(ctx, size):
    depth = ctx.depth_texture(size)
    depth.compare_func = ''
    depth.filter = (moderngl.NEAREST, moderngl.NEAREST)
    depth.repeat_x = depth.repeat_y = False
    return depth, ctx.framebuffer(depth_attachment=depth)


class ShadowMap:
    """Shadows from the sun."""

    def __init__(self, ctx, bodies, resolution=4096, extent=30):
        self.ctx = ctx
        self.extent = extent
        self.texel = 2 * extent / resolution
        self.shader = create_shader(ctx, 'shadow')
        self.depth, self.framebuffer = make_depth_target(ctx, (resolution, resolution))
        self.casters = make_casters(ctx, self.shader, bodies)

    def render(self, light, scene_shader, focus, extra=()):
        # Follow the focus point in whole texels so shadow edges don't shimmer.
        up = glm.vec3(0, 0, 1) if abs(light.y) > 0.99 else glm.vec3(0, 1, 0)
        view = glm.lookAt(glm.vec3(0), -light, up)
        center = view * glm.vec3(focus)
        x = round(center.x / self.texel) * self.texel
        y = round(center.y / self.texel) * self.texel
        e = self.extent
        matrix = glm.ortho(x - e, x + e, y - e, y + e, -center.z - 45, -center.z + 45) * view

        self.framebuffer.use()
        self.framebuffer.clear(depth=1.0)
        self.shader['light_matrix'].write(matrix.to_bytes())
        for body, vao in self.casters:
            self.shader['transform'].write(body.transform.to_bytes())
            vao.render()
        for transform, vao in extra:
            self.shader['transform'].write(transform)
            vao.render()

        self.ctx.screen.use()
        self.depth.use(1)
        scene_shader['shadow_map'] = 1
        scene_shader['light_matrix'].write(matrix.to_bytes())


class PointShadowMap:
    """Shadows from point lights.

    One depth texture holds a row per light and a column per direction.
    point_visibility() in shaders/default.frag relies on this layout, on the
    order of FACES and on the near plane being 1% of the light's radius.
    """

    # (forward, up) for +X, -X, +Y, -Y, +Z, -Z
    FACES = (
        ((1, 0, 0), (0, 1, 0)), ((-1, 0, 0), (0, 1, 0)),
        ((0, 1, 0), (0, 0, 1)), ((0, -1, 0), (0, 0, 1)),
        ((0, 0, 1), (0, 1, 0)), ((0, 0, -1), (0, 1, 0)),
    )

    def __init__(self, ctx, bodies, shader):
        self.ctx = ctx
        self.shader = shader
        self.casters = make_casters(ctx, self.shader, bodies)
        self.rows = 0
        self.depth = self.framebuffer = None

    def _resize(self, rows):
        if self.depth:
            self.framebuffer.release()
            self.depth.release()
        self.rows = rows
        # Use smaller tiles for many lights to limit graphics memory.
        self.tile = 1024 if rows <= 6 else 512
        self.depth, self.framebuffer = make_depth_target(self.ctx, (6 * self.tile, rows * self.tile))

    def render(self, lights, scene_shader, extra=None):
        """`extra` is a function that gives more casters near a point."""
        scene_shader['point_shadows'] = 2
        if not lights:
            return
        if len(lights) > self.rows:
            self._resize(len(lights))

        self.framebuffer.viewport = (0, 0, *self.framebuffer.size)
        self.framebuffer.use()
        self.framebuffer.clear(depth=1.0)
        everything = [(body, body.transform, vao) for body, vao in self.casters]
        for row, light in enumerate(lights):
            position = glm.vec3(*light.position)
            casters = [(transform.to_bytes(), vao) for body, transform, vao in everything
                       if glm.distance(position, transform[3].xyz) < light.radius + body.reach]
            if extra:
                casters += extra(position, light.radius)
            projection = glm.perspective(glm.radians(90), 1, light.radius * 0.01, light.radius)
            for column, (forward, up) in enumerate(self.FACES):
                # A beam can't reach the squares behind it. 55 degrees is a square's corner.
                if light.aim and glm.dot(glm.vec3(light.aim), glm.vec3(forward)) < math.cos(
                        math.radians(min(light.spread + 55, 180))):
                    continue
                view = glm.lookAt(position, position + glm.vec3(forward), glm.vec3(up))
                self.framebuffer.viewport = (column * self.tile, row * self.tile, self.tile, self.tile)
                self.shader['light_matrix'].write((projection * view).to_bytes())
                for transform, vao in casters:
                    self.shader['transform'].write(transform)
                    vao.render()

        self.ctx.screen.use()
        self.depth.use(2)
        scene_shader['point_shadow_tile'] = float(self.tile)
