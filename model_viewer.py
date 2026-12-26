from pygame.transform import scale
from pyglm.glm import project
from pyexpat import model
from pickle import OBJ
from ast import mod
from curses import raw
import sys
import glm
import math
import time

import pywavefront

import pygame
import moderngl
from array import array

pygame.init()

window = pygame.display.set_mode((960,540),pygame.DOUBLEBUF | pygame.OPENGL)
pygame.display.set_caption("moderngl")

surf = pygame.image.load('cat.png')
surf = pygame.transform.scale(surf,(surf.get_size()[0]/4,surf.get_size()[1]/4)).convert()

clock = pygame.Clock()

ctx = moderngl.create_context()
ctx.enable(moderngl.DEPTH_TEST)
ctx.enable(moderngl.CULL_FACE)

def use_screen():
    ctx.screen.use()
    ctx.viewport = (0,0, *pygame.display.get_window_size())

def create_shader(vert_path,frag_path):
    f = open(vert_path,'r')
    vert_raw = f.read()
    f.close()
    f = open(frag_path,'r')
    frag_raw = f.read()
    f.close()

    return ctx.program(vert_raw,frag_raw)

def pg2tx(surf):
    channels = 4
    new_tex = ctx.texture(surf.get_size(),channels)
    new_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
    new_tex.swizzle = 'BGRA'
    new_tex.write(pygame.transform.flip(surf,False,True).get_view('1'))

    return new_tex

class OBJModel:
    def __init__(self,path,shader):
        self.scene = pywavefront.Wavefront(path) if path else None
        self.shader = shader

        self.objects = {}

        if self.scene:
            for name, material in self.scene.materials.items():
                if material.vertex_format != 'T2F_N3F_V3F':
                    print("Warning Unhandled Vertex Format")
                    continue
                tex = pg2tx(pygame.image.load(material.texture.path).convert())
                vert_buffer = ctx.buffer(data=array('f', material.vertices))
                vao = ctx.vertex_array(self.shader, [(vert_buffer, '2f 3f 3f', 'vert_uv','vert_norm','vert_pos')])
                self.objects[name] = (vao,tex)

    def render(self, transform, proj_view,light, mode=moderngl.TRIANGLES):
        self.shader['transform'].write(transform.to_bytes())
        self.shader['proj_view'].write(proj_view.to_bytes())
        self.shader['light'] = tuple(light)
        self.shader['tex'] = 0
        for objects in self.objects.values():
            objects[1].use(0)
            objects[0].render(mode=mode)

class Camera:
    def __init__(self):
        self.pos = glm.vec3(0,0,3)
        self.angle = glm.vec2(0,0)
        self.fovy = math.pi / 2
        self.znear = 0.01
        self.zfar = 20.0
        self.aspect = window.get_width() / window.get_height()
        self.up = glm.vec3(0,1,0)
        self.global_light = glm.normalize(glm.vec3(0.5,1.0,.2))

    @property
    def forward(self):
        return glm.rotate(self.angle.y,glm.vec3(0,1,0)) * glm.rotate(self.angle.x, glm.vec3(1,0,0)) * glm.vec3(0,0,-1)   

    def get_matrix(self):
        return glm.perspective(self.fovy, self.aspect, self.znear, self.zfar) * glm.lookAt(self.pos,self.pos + self.forward,self.up)


model_program = create_shader('model.vert','model.frag')

class CameraPane:
    def __init__(self, shader, dimensions=(1024, 1024)):
        self.dimensions = dimensions
        self.shader = shader
        self.cam = Camera()
        self.cam.aspect = self.dimensions[0] / self.dimensions[1]

        raw_quad = [
            # UV(x), UV(y), norm(x), norm(y), norm(z), pos(x), pos(y), pos(z)
            0.0, 0.0, 0.0, 0.0, 1.0, -1.0, -1.0, 0.0,
            1.0, 0.0, 0.0, 0.0, 1.0, 1.0, -1.0, 0.0,
            0.0, 1.0, 0.0, 0.0, 1.0, -1.0, 1.0, 0.0,
            1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0, 0.0,
        ]
        simple_quad_buffer = ctx.buffer(data=array('f', raw_quad))

        self.tex = ctx.texture(self.dimensions, 4, dtype='f1')
        self.depth_tex = ctx.depth_texture(self.dimensions)
        self.fbo = ctx.framebuffer(color_attachments=[self.tex], depth_attachment=self.depth_tex)

        quad_vao = ctx.vertex_array(self.shader, [(simple_quad_buffer, '2f 3f 3f', 'vert_uv', 'vert_norm', 'vert_pos')])
        self.pane = OBJModel(None, shader)
        self.pane.objects['pane'] = (quad_vao, self.tex)

    def clear(self):
        self.fbo.use()
        ctx.viewport = (0, 0, *self.dimensions)
        self.fbo.clear(1.0, 0.0, 0.0, 1.0)

    def render(self, transform, proj_view, light):
        self.pane.render(transform, proj_view, light, mode=moderngl.TRIANGLE_STRIP)


lantern = OBJModel('models/lantern.obj', model_program)
ak47 = OBJModel('models/ak47.obj', model_program)
crate = OBJModel('models/wood_crate.obj', model_program)

pane = CameraPane(model_program)
cam = Camera()

keys = {
    'forward' : [pygame.K_w,False],
    'backward' : [pygame.K_s,False],
    'right' : [pygame.K_d,False],
    'left' : [pygame.K_a,False],
    'up' : [pygame.K_SPACE,False],
    'down' : [pygame.K_LSHIFT,False],
    'tilt_up' : [pygame.K_KP8,False],
    'tilt_down' : [pygame.K_KP2,False],
    'tilt_right' : [pygame.K_KP6,False],
    'tilt_left' : [pygame.K_KP4,False],
    
}

last_frame = time.time()

while True:
    frame_time = time.time()
    dt = frame_time - last_frame

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == pygame.KEYDOWN:
            for key in keys:
                if event.key == keys[key][0]:
                    keys[key][1] = True
        if event.type == pygame.KEYUP:
            for key in keys:
                if event.key == keys[key][0]:
                    keys[key][1] = False

    ctx.clear(0.5,.5,.5,1.0)

    if keys['forward'][1]:
        cam.pos += cam.forward * dt
    if keys['backward'][1]:
        cam.pos -= cam.forward * dt
    if keys['right'][1]:
        cam.pos += glm.cross(cam.forward,cam.up) * dt
    if keys['left'][1]:
        cam.pos -= glm.cross(cam.forward,cam.up) * dt
    if keys['up'][1]:
        cam.pos += cam.up * dt
    if keys['down'][1]:
        cam.pos -= cam.up * dt
    if keys['tilt_up'][1]:
        cam.angle[0] = min(cam.angle[0] + dt * 2, math.pi /2)
    if keys['tilt_down'][1]:
        cam.angle[0] = max(cam.angle[0] - dt * 2, -math.pi /2)
    if keys['tilt_right'][1]:
        cam.angle[1] -= dt * 2
    if keys['tilt_left'][1]:
        cam.angle[1] += dt * 2


    for camera in [cam,pane.cam]:
        if camera == cam:
            use_screen()
        if camera == pane.cam:
            pane.clear()

        proj_view_matrix = camera.get_matrix()

        lantern.render(glm.rotate(time.time() % math.tau, glm.vec3(0,1,0)), proj_view_matrix,camera.global_light)
        
        for x in range(9):
            crate.render(glm.translate(glm.vec3(-4 + x, -.65, 0)) * glm.scale(glm.vec3(0.3)),proj_view_matrix,cam.global_light)

        for x in range(11):
            for y in range(11):
                seed = (2.348012 ** (y * 11 + x)) % math.tau
                seed2 = (3.198712 ** (y * 11 + x)) % math.tau
                ak47.render(glm.translate(glm.vec3(-10 + x * 2, -10 + y * 2, -2)) * glm.rotate((seed + time.time() * seed) % math.tau, glm.vec3(0,1,0)) * glm.rotate((seed2 + time.time() * seed2) % math.tau, glm.vec3(0,0,1)),proj_view_matrix,cam.global_light)
    use_screen()
    pane.render(glm.translate(glm.vec3(0,0,-5)) * glm.scale(glm.vec3(2.0)), cam.get_matrix(), cam.global_light)

    pygame.display.flip()


    last_frame = frame_time


