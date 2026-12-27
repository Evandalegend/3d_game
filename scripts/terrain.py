import math
import random


def smoothstep(low, high, value):
    t = min(max((value - low) / (high - low), 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Terrain:
    """The shape of the endless world: ground height and roads at any point.

    Everything follows from the seed, so any piece can be made on its own.
    Two families of winding roads cross each other. 'a' roads run along z and
    'b' roads run along x.
    """

    ROAD_HALF = 4.0
    SPACING = 160.0
    OFFSET = {'a': 60.0, 'b': 75.0}
    # The flat starting area, as center x, center z and half size.
    PAD = (0.0, -5.0, 20.0)
    PAD_HEIGHT = -1.55  # just under the floor that covers it

    def __init__(self, seed=1):
        self.seed = seed
        rng = random.Random(seed)

        def waves(settings):
            result = []
            for length, height in settings:
                angle, k = rng.uniform(0, math.tau), math.tau / length
                result.append((math.cos(angle) * k, math.sin(angle) * k, rng.uniform(0, math.tau), height))
            return result

        self.slopes = waves(((420, 7.0), (260, 3.5), (170, 1.5)))
        self.hills = waves(((64, 1.8), (43, 1.3), (29, 0.8), (19, 0.4)))
        self.base = 0.0
        self.base = self.PAD_HEIGHT - self.road_height(self.PAD[0], self.PAD[1])
        self.phases = {}

    @staticmethod
    def _sum(waves, x, z):
        return sum(h * math.sin(x * a + z * b + c) for a, b, c, h in waves)

    def road_height(self, x, z):
        """Long gentle slopes that roads follow."""
        return self.base + self._sum(self.slopes, x, z)

    def road(self, kind, index, along):
        """Sideways position of a road's center, and its slope and bend there."""
        key = kind, index
        if key not in self.phases:
            rng = random.Random(f'{self.seed}/{kind}/{index}')
            self.phases[key] = rng.uniform(0, math.tau), rng.uniform(0, math.tau)
        p, q = self.phases[key]
        a, b = 0.02 * along + p, 0.035 * along + q
        center = self.OFFSET[kind] + index * self.SPACING + 12 * math.sin(a) + 8 * math.sin(b)
        return (center, 0.24 * math.cos(a) + 0.28 * math.cos(b),
                -0.0048 * math.sin(a) - 0.0098 * math.sin(b))

    def nearest_road(self, kind, x, z):
        """Index of the closest road of one family."""
        across, along = (x, z) if kind == 'a' else (z, x)
        guess = math.floor((across - self.OFFSET[kind]) / self.SPACING)
        return min((guess, guess + 1), key=lambda i: abs(across - self.road(kind, i, along)[0]))

    def road_distance(self, kind, index, x, z):
        """Signed distance from a road's center line."""
        across, along = (x, z) if kind == 'a' else (z, x)
        center, slope, _ = self.road(kind, index, along)
        return (across - center) / math.sqrt(1 + slope * slope)

    def distance_to_roads(self, x, z):
        return min(abs(self.road_distance(k, self.nearest_road(k, x, z), x, z)) for k in 'ab')

    def distance_to_pad(self, x, z):
        cx, cz, half = self.PAD
        return math.hypot(max(abs(x - cx) - half, 0), max(abs(z - cz) - half, 0))

    def height(self, x, z):
        pad = smoothstep(1, 14, self.distance_to_pad(x, z))
        if pad == 0:
            return self.PAD_HEIGHT
        wild = smoothstep(self.ROAD_HALF + 3, self.ROAD_HALF + 14, self.distance_to_roads(x, z))
        height = self.road_height(x, z)
        if wild:
            height += wild * self._sum(self.hills, x, z)
        return self.PAD_HEIGHT + pad * (height - self.PAD_HEIGHT)

    def needs_rail(self, kind, index, along, side):
        """Rails guard the outside of bends and places where the ground drops away."""
        center, slope, bend = self.road(kind, index, along)
        length = math.sqrt(1 + slope * slope)

        def point(distance):
            across, forward = center + side * distance / length, along - side * distance * slope / length
            return (across, forward) if kind == 'a' else (forward, across)

        # Leave gaps where another road crosses.
        other = 'b' if kind == 'a' else 'a'
        x, z = point(0)
        if abs(self.road_distance(other, self.nearest_road(other, x, z), x, z)) < self.ROAD_HALF + 7:
            return False
        if bend * side < -0.009:
            return True
        return self.height(*point(self.ROAD_HALF + 11)) < self.height(x, z) - 1.0
