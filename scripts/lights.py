import math
from array import array
from dataclasses import dataclass

from scripts.moderngl_utils import create_shader
from scripts.shapes.sphere import round_vertices


@dataclass
class PointLight:
    """Shines in every direction, fading to nothing at `radius` units.

    Set `aim` to make it a spotlight: a beam `spread` degrees to each side.
    """
    position: tuple
    color: tuple = (1.0, 1.0, 1.0)
    radius: float = 5.0
    intensity: float = 1.0
    aim: tuple | None = None
    spread: float = 30.0
    on: bool = True


class PointLights:
    """Sends point lights to the scene shader and draws a small bulb at each.

    Lights can be changed, added or removed at any time through `lights`.
    """

    def __init__(self, ctx, scene_shader, lights=(), bulb_radius=0.06):
        self.scene_shader = scene_shader
        # The array size in shaders/default.frag sets the limit.
        self.max_lights = scene_shader['point_places'].array_length
        self.lights = list(lights)

        self.bulb_shader = create_shader(ctx, 'bulb')
        self.bulb_buffer = ctx.buffer(round_vertices(bulb_radius))
        # Skip UVs and normals, bulbs are a flat color.
        self.bulb = ctx.vertex_array(self.bulb_shader, [(self.bulb_buffer, '20x 3f', 'vert_pos')])

    @property
    def active(self):
        return [light for light in self.lights if light.on]

    def upload(self):
        """Call each frame before drawing the scene."""
        lights = self.active
        if len(lights) > self.max_lights:
            raise ValueError(f"Too many point lights: {len(lights)}, limit is {self.max_lights}")
        places = array('f')
        colors = array('f')
        aims = array('f')
        for light in lights:
            if light.radius <= 0:
                raise ValueError("Light radius must be positive")
            places.extend((*light.position, light.radius))
            colors.extend(c * light.intensity for c in light.color)
            # -2 is wider than any beam, so the light shines everywhere.
            aims.extend((*light.aim, math.cos(math.radians(light.spread))) if light.aim else (0, 0, 0, -2))
        unused = self.max_lights - len(lights)
        places.extend([0.0] * 4 * unused)
        colors.extend([0.0] * 3 * unused)
        aims.extend([0.0] * 4 * unused)

        self.scene_shader['point_count'] = len(lights)
        self.scene_shader['point_places'].write(places)
        self.scene_shader['point_colors'].write(colors)
        self.scene_shader['point_aims'].write(aims)

    def render(self, camera_matrix):
        self.bulb_shader['camera_matrix'].write(camera_matrix.to_bytes())
        for light in self.active:
            self.bulb_shader['center'] = tuple(light.position)
            self.bulb_shader['color'] = tuple(light.color)
            self.bulb.render()
