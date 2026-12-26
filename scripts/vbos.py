from scripts.moderngl_utils import pg2tx,create_shader,OBJModel
import moderngl
import pygame
from array import array

class Plane():
    def __init__(self,ctx,shader,tex):
        print(shader,tex)
        self.shader = shader if shader else create_shader(ctx,'default.vert','default.frag')
        self.tex = tex if tex else pg2tx(ctx,pygame.image.load('cat.png').convert())

        print(self.shader,self.tex)

        verts = [
            0.0, 0.0, 0.0, 1.0, 0.0,-1.0, 0.0, 1.0,
            1.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0,
            0.0, 1.0, 0.0, 1.0, 0.0,-1.0, 0.0,-1.0,
            1.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, -1.0,
        ]
        
        self.plane_buffer = ctx.buffer(data=array('f',verts))
        self.vertex_array = ctx.vertex_array(self.shader,[(self.plane_buffer,'2f 3f 3f','vert_uv','vert_norm','vert_pos')])

        self.model = OBJModel(ctx,None,self.shader)
        self.model.objects['plane'] = (self.vertex_array,self.tex)

    def render(self,transform,light,camera_matrix,mode=moderngl.TRIANGLE_STRIP):
        self.model.render(transform,camera_matrix,light,mode)

        



    