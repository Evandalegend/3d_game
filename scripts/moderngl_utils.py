import moderngl
import pygame
import pywavefront
from array import array
from scripts.const import SHADER_DIR

def create_shader(ctx,name):
    """Build shaders/<name>.vert and shaders/<name>.frag into a program."""
    return ctx.program(
        (SHADER_DIR / f'{name}.vert').read_text(),
        (SHADER_DIR / f'{name}.frag').read_text(),
    )

def pg2tx(ctx,surf):
    channels = 4
    new_tex = ctx.texture(surf.get_size(),channels)
    new_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
    new_tex.swizzle = 'BGRA'
    new_tex.write(pygame.transform.flip(surf,False,True).get_view('1'))

    return new_tex

class OBJModel:
    def __init__(self,ctx,path,shader):
        self.scene = pywavefront.Wavefront(path) if path else None
        self.shader = shader

        self.objects = {}

        if self.scene:
            for name, material in self.scene.materials.items():
                if material.vertex_format != 'T2F_N3F_V3F':
                    print("Warning Unhandled Vertex Format")
                    continue
                tex = pg2tx(ctx,pygame.image.load(material.texture.path).convert())
                vert_buffer = ctx.buffer(data=array('f', material.vertices))
                vao = ctx.vertex_array(self.shader, [(vert_buffer, '2f 3f 3f', 'vert_uv','vert_norm','vert_pos')])
                self.objects[name] = (vao,tex)

    def render(self, transform, camera_matrix,light, mode=moderngl.TRIANGLES):
        self.shader['transform'].write(transform.to_bytes())
        self.shader['camera_matrix'].write(camera_matrix.to_bytes())
        self.shader['light'] = tuple(light)
        self.shader['tex'] = 0
        for objects in self.objects.values():
            objects[1].use(0)
            objects[0].render(mode=mode)