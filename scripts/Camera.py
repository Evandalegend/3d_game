from scripts.const import WIN_SIZE
import math
import glm
import pygame


class Camera():
    def __init__(self,dimensions=WIN_SIZE):
        self.pos = glm.vec3(0,0,0)
        self.up = glm.vec3(0,1,0)
        self.tilt = glm.quat(1,0,0,0) # leans the whole view, for falling over
        self.yaw = 0.0
        self.pitch = 0.0
        # Stop short of straight up/down, where forward lines up with up.
        self.max_pitch = math.radians(89)
        self.sensitivity = 0.002
        self.fovy = math.pi / 2
        self.aspect = dimensions[0] / dimensions[1]
        self.near = 0.05
        self.far = 200.0

        self.keys = {
            'forward' : pygame.K_w,
            'backward' : pygame.K_s,
            'left' : pygame.K_a,
            'right' : pygame.K_d,
            'jump' : pygame.K_SPACE,
        }

    @property
    def forward(self):
        return glm.vec3(
            -math.sin(self.yaw) * math.cos(self.pitch),
            math.sin(self.pitch),
            -math.cos(self.yaw) * math.cos(self.pitch),
        )

    def look(self,dx,dy):
        """Turn by a mouse movement in pixels."""
        self.yaw = (self.yaw - dx * self.sensitivity) % math.tau
        self.pitch = glm.clamp(self.pitch - dy * self.sensitivity,-self.max_pitch,self.max_pitch)

    def walk_direction(self):
        """Level direction for the movement keys held, ignoring pitch."""
        held = pygame.key.get_pressed()
        forward = glm.vec3(-math.sin(self.yaw),0,-math.cos(self.yaw))
        right = glm.cross(forward,self.up)
        move = (forward * (held[self.keys['forward']] - held[self.keys['backward']])
                + right * (held[self.keys['right']] - held[self.keys['left']]))
        return glm.normalize(move) if glm.length(move) > 1e-6 else move

    def pedals(self):
        """Car controls held: throttle, steering and handbrake."""
        held = pygame.key.get_pressed()
        return (held[self.keys['forward']] - held[self.keys['backward']],
                held[self.keys['left']] - held[self.keys['right']],
                held[self.keys['jump']])

    @property
    def jumping(self):
        return pygame.key.get_pressed()[self.keys['jump']]

    @property
    def get_matrix(self):
        return glm.perspective(self.fovy,self.aspect,self.near,self.far) * glm.lookAt(self.pos,self.pos + self.tilt * self.forward,self.tilt * self.up)
