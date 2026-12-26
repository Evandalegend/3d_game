from array import array
from dataclasses import dataclass

from scripts.moderngl_utils import create_shader
from scripts.shapes.sphere import round_vertices


@dataclass
class PointLight:
    """Shines in every direction, fading to nothing at `radius` units."""
    position: tuple
    color: tuple = (1.0, 1.0, 1.0)
    radius: float = 5.0
    intensity: float = 1.0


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

    def upload(self):
        """Call each frame before drawing the scene."""
        if len(self.lights) > self.max_lights:
            raise ValueError(f"Too many point lights: {len(self.lights)}, limit is {self.max_lights}")
        places = array('f')
        colors = array('f')
        for light in self.lights:
            if light.radius <= 0:
                raise ValueError("Light radius must be positive")
            places.extend((*light.position, light.radius))
            colors.extend(c * light.intensity for c in light.color)
        unused = self.max_lights - len(self.lights)
        places.extend([0.0] * 4 * unused)
        colors.extend([0.0] * 3 * unused)

        self.scene_shader['point_count'] = len(self.lights)
        self.scene_shader['point_places'].write(places)
        self.scene_shader['point_colors'].write(colors)

    def render(self, camera_matrix):
        self.bulb_shader['camera_matrix'].write(camera_matrix.to_bytes())
        for light in self.lights:
            self.bulb_shader['center'] = tuple(light.position)
            self.bulb_shader['color'] = tuple(light.color)
            self.bulb.render()
