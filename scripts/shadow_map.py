import glm
import moderngl

from scripts.moderngl_utils import create_shader


class ShadowMap:
    def __init__(self, ctx, bodies, resolution=2048):
        self.ctx = ctx
        self.shader = create_shader(ctx, 'shadow.vert', 'shadow.frag')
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

    def render(self, light, scene_shader):
        # Cover the six-unit floor and the drop area above it.
        center = glm.vec3(0, 0, -5)
        up = glm.vec3(0, 0, 1) if abs(light.y) > 0.99 else glm.vec3(0, 1, 0)
        view = glm.lookAt(center + light * 10, center, up)
        matrix = glm.ortho(-5, 5, -5, 5, 0.1, 20) * view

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
