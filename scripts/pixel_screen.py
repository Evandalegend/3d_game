import moderngl

from scripts.moderngl_utils import create_shader


class PixelScreen:
    """Low resolution target that is scaled up to the window with hard pixels."""

    def __init__(self, ctx, window_size, scale):
        self.ctx = ctx
        size = (max(window_size[0] // scale, 1), max(window_size[1] // scale, 1))
        self.color = ctx.texture(size, 4)
        self.color.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.framebuffer = ctx.framebuffer(
            color_attachments=[self.color], depth_attachment=ctx.depth_renderbuffer(size)
        )
        self.shader = create_shader(ctx, 'screen')
        self.triangle = ctx.vertex_array(self.shader, [])

    def use(self):
        """Send everything drawn from here on to the low resolution target."""
        self.framebuffer.use()

    def show(self):
        """Draw the finished picture to the window."""
        self.ctx.screen.use()
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.color.use(0)
        self.shader['tex'] = 0
        self.triangle.render(vertices=3)
        self.ctx.enable(moderngl.DEPTH_TEST)
