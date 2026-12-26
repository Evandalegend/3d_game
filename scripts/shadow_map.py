import glm
import moderngl

from scripts.moderngl_utils import create_shader


class ShadowMap:
    def __init__(self, ctx, bodies, resolution=4096, extent=10):
        self.ctx = ctx
        self.extent = extent
        self.texel = 2 * extent / resolution
        self.shader = create_shader(ctx, 'shadow')
        self.depth = ctx.depth_texture((resolution, resolution))
        self.depth.compare_func = ''
        self.depth.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.depth.repeat_x = self.depth.repeat_y = False
        self.framebuffer = ctx.framebuffer(depth_attachment=self.depth)
        # Skip UVs and normals in the shared physics mesh buffers.
        self.casters = [
            (body, ctx.vertex_array(self.shader, [(body.buffer, '20x 3f', 'vert_pos')]))
            for body in bodies
        ]

    def render(self, light, scene_shader, focus):
        # Follow the focus point in whole texels so shadow edges don't shimmer.
        up = glm.vec3(0, 0, 1) if abs(light.y) > 0.99 else glm.vec3(0, 1, 0)
        view = glm.lookAt(glm.vec3(0), -light, up)
        center = view * glm.vec3(focus)
        x = round(center.x / self.texel) * self.texel
        y = round(center.y / self.texel) * self.texel
        e = self.extent
        matrix = glm.ortho(x - e, x + e, y - e, y + e, -center.z - 10, -center.z + 10) * view

        self.framebuffer.use()
        self.framebuffer.clear(depth=1.0)
        self.shader['light_matrix'].write(matrix.to_bytes())
        for body, vao in self.casters:
            self.shader['transform'].write(body.transform.to_bytes())
            vao.render()

        self.ctx.screen.use()
        self.depth.use(1)
        scene_shader['shadow_map'] = 1
        scene_shader['light_matrix'].write(matrix.to_bytes())
