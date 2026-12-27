import math
import random
from array import array

import glm
import pybullet as p

from scripts.mesh_tools import box, polygon, prism, ring
from scripts.terrain import Terrain

SIZE = 40  # width of a chunk
CELLS = 20  # ground squares along each side of a chunk
RAIL_STEP = 4  # distance between posts
RAIL_DISTANCE = Terrain.ROAD_HALF + 1.2
TREE_SIDES = 6


def _tree_mesh():
    out = array('f')
    prism(out, 'bark', ring(0.22, -0.5, TREE_SIDES), ring(0.14, 2.0, TREE_SIDES))
    for color, radius, low, high in (('leaf', 1.7, 1.4, 3.6), ('leaf', 1.35, 2.6, 4.6),
                                     ('leaf_light', 0.95, 3.7, 5.6)):
        base = ring(radius, low, TREE_SIDES)
        for i in range(TREE_SIDES):
            polygon(out, color, (base[i], base[(i + 1) % TREE_SIDES], (0, high, 0)))
        polygon(out, color, base[::-1])
    return out


class Chunk:
    """One square of the world: ground, trees and guard rails.

    The parts you see and the parts you can hit are made separately, as
    collisions are only needed close to moving things.
    """

    tree = None

    def __init__(self, terrain, key):
        self.terrain = terrain
        self.key = key
        self.x, self.z = key[0] * SIZE, key[1] * SIZE
        self.center = glm.vec3(self.x + SIZE / 2, 0, self.z + SIZE / 2)
        step = SIZE / CELLS
        # One extra row all round, so slopes match up with the neighbours.
        self.heights = [[terrain.height(self.x + i * step, self.z + j * step)
                         for i in range(-1, CELLS + 2)] for j in range(-1, CELLS + 2)]
        self.center.y = self.heights[CELLS // 2][CELLS // 2]
        self.trees = self._place_trees()
        self.rails = self._place_rails()
        self.gpu = ()
        self.bodies = []
        self.shape = None

    def _place_trees(self):
        rng = random.Random(f'{self.terrain.seed}/trees/{self.key}')
        trees = []
        for _ in range(16):
            x, z = self.x + rng.random() * SIZE, self.z + rng.random() * SIZE
            scale, turn, keep = rng.uniform(0.8, 1.6), rng.uniform(0, math.tau), rng.random()
            # Slow waves make thick woods in some places and clearings in others.
            density = 0.55 + 0.45 * math.sin(x * 0.021 + self.terrain.seed) * math.cos(z * 0.027)
            if (keep < density and self.terrain.distance_to_roads(x, z) > RAIL_DISTANCE + 3
                    and self.terrain.distance_to_pad(x, z) > 5):
                trees.append((x, self.terrain.height(x, z), z, scale, turn))
        return trees

    def _place_rails(self):
        """List of (start, end) points at ground level."""
        rails = []
        terrain = self.terrain
        for kind in 'ab':
            index = terrain.nearest_road(kind, self.center.x, self.center.z)
            origin = self.z if kind == 'a' else self.x
            for side in (-1, 1):
                points = []
                for n in range(SIZE // RAIL_STEP + 1):
                    along = origin + n * RAIL_STEP
                    center, slope, _ = terrain.road(kind, index, along)
                    across = center + side * RAIL_DISTANCE * math.sqrt(1 + slope * slope)
                    x, z = (across, along) if kind == 'a' else (along, across)
                    points.append(glm.vec3(x, terrain.height(x, z), z))
                for n, (start, end) in enumerate(zip(points, points[1:])):
                    # The chunk that holds the start of a piece owns it.
                    if not (self.x <= start.x < self.x + SIZE and self.z <= start.z < self.z + SIZE):
                        continue
                    if terrain.needs_rail(kind, index, origin + (n + 0.5) * RAIL_STEP, side):
                        rails.append((start, end))
        return rails

    # Drawing

    def _ground_vertices(self):
        terrain, step, h = self.terrain, SIZE / CELLS, self.heights
        # In a square this small only one road of each family can come close.
        a = terrain.nearest_road('a', self.center.x, self.center.z)
        b = terrain.nearest_road('b', self.center.x, self.center.z)
        out = array('f')
        for j in range(CELLS + 1):
            for i in range(CELLS + 1):
                x, z = self.x + i * step, self.z + j * step
                nx = h[j + 1][i] - h[j + 1][i + 2]
                nz = h[j][i + 1] - h[j + 2][i + 1]
                length = math.sqrt(nx * nx + 4 * step * step + nz * nz)
                # The UV holds the distance to each road, which the shader paints.
                out.extend((terrain.road_distance('a', a, x, z), terrain.road_distance('b', b, x, z),
                            nx / length, 2 * step / length, nz / length, x, h[j + 1][i + 1], z))
        return out

    def _prop_vertices(self):
        if Chunk.tree is None:
            Chunk.tree = _tree_mesh()
        out = array('f')
        tree = Chunk.tree
        for tx, ty, tz, scale, turn in self.trees:
            c, s = math.cos(turn), math.sin(turn)
            for i in range(0, len(tree), 8):
                u, v, nx, ny, nz, x, y, z = tree[i:i + 8]
                out.extend((u, v, c * nx + s * nz, ny, c * nz - s * nx,
                            tx + scale * (c * x + s * z), ty + scale * y, tz + scale * (c * z - s * x)))
        for start, end in self.rails:
            side = glm.normalize(glm.cross(end - start, glm.vec3(0, 1, 0))) * 0.05
            low, high = glm.vec3(0, 0.45, 0), glm.vec3(0, 0.8, 0)
            prism(out, 'rail', [start - side + low, start + side + low, end + side + low, end - side + low],
                  [start - side + high, start + side + high, end + side + high, end - side + high])
            x, y, z = start
            box(out, 'post', (x - 0.08, y - 0.4, z - 0.08), (x + 0.08, y + 0.7, z + 0.08))
        return out

    def show(self, ctx, shader, shadow_shader, indices):
        layout = '2f 3f 3f', 'vert_uv', 'vert_norm', 'vert_pos'
        ground = ctx.buffer(self._ground_vertices())
        self.ground = ctx.vertex_array(shader, [(ground, *layout)], index_buffer=indices)
        self.gpu = [self.ground, ground]
        self.props = self.shadow = None
        vertices = self._prop_vertices()
        if vertices:
            props = ctx.buffer(vertices)
            self.props = ctx.vertex_array(shader, [(props, *layout)])
            self.shadow = ctx.vertex_array(shadow_shader, [(props, '20x 3f', 'vert_pos')])
            self.gpu += [self.props, self.shadow, props]

    def hide(self):
        for item in self.gpu:
            item.release()
        self.gpu = ()

    # Collisions

    def make_solid(self, shapes):
        self.shape = shapes.take_ground([[h - self.center.y for h in row[1:-1]] for row in self.heights[1:-1]])
        self._add(shapes, self.shape, self.center, shapes.UPRIGHT)
        for x, y, z, _, _ in self.trees:
            self._add(shapes, shapes.trunk, (x, y + 1.5, z))
        for start, end in self.rails:
            along = end - start
            yaw = math.atan2(-along.x, -along.z)
            pitch = math.atan2(along.y, math.hypot(along.x, along.z))
            turn = glm.angleAxis(yaw, glm.vec3(0, 1, 0)) * glm.angleAxis(pitch, glm.vec3(1, 0, 0))
            self._add(shapes, shapes.rail(glm.length(along)), (start + end) / 2 + glm.vec3(0, 0.4, 0),
                      (turn.x, turn.y, turn.z, turn.w))

    def _add(self, shapes, shape, position, orientation=(0, 0, 0, 1)):
        self.bodies.append(p.createMultiBody(0, shape, basePosition=tuple(position),
                                             baseOrientation=orientation, physicsClientId=shapes.client))

    def make_ghost(self, shapes):
        for body in self.bodies:
            p.removeBody(body, physicsClientId=shapes.client)
        shapes.give_back_ground(self.shape)
        self.bodies, self.shape = [], None


class Shapes:
    """Collision shapes shared by all chunks.

    PyBullet doesn't free the memory of removed shapes, so they are reused.
    """

    # Bullet builds height grids and cylinders along Z, this turns them upright.
    UPRIGHT = p.getQuaternionFromEuler((-math.pi / 2, 0, 0))
    TALLEST = 60.0  # most the ground may differ from a chunk's center

    def __init__(self, client):
        self.client = client
        self.trunk = p.createCollisionShape(p.GEOM_CYLINDER, radius=0.25, height=4,
                                            collisionFrameOrientation=self.UPRIGHT, physicsClientId=client)
        self.rails = {}
        self.spare = []

    def rail(self, length):
        length = math.ceil(length * 20) / 20
        if length not in self.rails:
            self.rails[length] = p.createCollisionShape(
                p.GEOM_BOX, halfExtents=(0.08, 0.45, length / 2), physicsClientId=self.client)
        return self.rails[length]

    def _ground(self, heights, **options):
        count, step = CELLS + 1, SIZE / CELLS
        return p.createCollisionShape(p.GEOM_HEIGHTFIELD, meshScale=(step, step, 1), heightfieldData=heights,
                                      numHeightfieldRows=count, numHeightfieldColumns=count,
                                      physicsClientId=self.client, **options)

    def take_ground(self, rows):
        if not self.spare:
            # The first heights fix the shape's bounds for good, so make them roomy.
            self.spare.append(self._ground([self.TALLEST, -self.TALLEST] + [0.0] * ((CELLS + 1) ** 2 - 2)))
        shape = self.spare.pop()
        # Turning the grid upright reverses its rows.
        self._ground([h for row in reversed(rows) for h in row], replaceHeightfieldIndex=shape)
        return shape

    def give_back_ground(self, shape):
        self.spare.append(shape)


class World:
    """Keeps the chunks around the player loaded and draws them."""

    VIEW = 4  # chunks visible in each direction

    def __init__(self, ctx, shader, shadow_shader, palette, client, seed=1):
        self.ctx = ctx
        self.shader = shader
        self.shadow_shader = shadow_shader
        self.palette = palette
        self.shapes = Shapes(client)
        self.terrain = Terrain(seed)
        self.chunks = {}
        row = CELLS + 1
        # Split each square along the same diagonal as Bullet does.
        triangles = []
        for j in range(CELLS):
            for i in range(CELLS):
                a = j * row + i
                triangles += [a, a + row, a + row + 1, a, a + row + 1, a + 1]
        self.indices = ctx.buffer(array('I', triangles))

    @staticmethod
    def key(position):
        return math.floor(position[0] / SIZE), math.floor(position[2] / SIZE)

    @staticmethod
    def around(key, radius):
        return {(key[0] + i, key[1] + j) for i in range(-radius, radius + 1)
                for j in range(-radius, radius + 1)}

    def _chunk(self, key):
        if key not in self.chunks:
            self.chunks[key] = Chunk(self.terrain, key)
        return self.chunks[key]

    def update(self, focus, movers, limit=1):
        """Load what is needed near `focus` and under every position in `movers`.

        At most `limit` chunks are added per call, to keep frames short.
        """
        middle = self.key(focus)

        def distance(key):
            return (key[0] - middle[0]) ** 2 + (key[1] - middle[1]) ** 2

        # Ground directly under something can't wait.
        under = {self.key(position) for position in movers}
        solid = set().union(*(self.around(key, 1) for key in under))
        missing = sorted((k for k in solid if k not in self.chunks or not self.chunks[k].bodies), key=distance)
        for key in missing:
            if key in under or limit > 0:
                self._chunk(key).make_solid(self.shapes)
                limit -= 1

        seen = self.around(middle, self.VIEW)
        if limit > 0:
            missing = sorted((k for k in seen if k not in self.chunks or not self.chunks[k].gpu), key=distance)
            for key in missing[:limit]:
                self._chunk(key).show(self.ctx, self.shader, self.shadow_shader, self.indices)

        # Unload one chunk further out than loading, so edges don't flicker.
        keep_seen = self.around(middle, self.VIEW + 1)
        keep_solid = set().union(*(self.around(key, 2) for key in under))
        for key, chunk in list(self.chunks.items()):
            if chunk.gpu and key not in keep_seen:
                chunk.hide()
            if chunk.bodies and key not in keep_solid:
                chunk.make_ghost(self.shapes)
            if not chunk.gpu and not chunk.bodies:
                del self.chunks[key]

    def shadow_casters(self, center, radius):
        """Trees and rails that could cast a shadow within `radius` of a point."""
        reach = radius + SIZE * 0.75 + 5
        identity = glm.mat4().to_bytes()
        return [(identity, chunk.shadow) for chunk in self.chunks.values()
                if chunk.gpu and chunk.shadow
                and glm.distance(chunk.center.xz, glm.vec3(center).xz) < reach]

    def render(self, light, camera_matrix, eye, forward):
        shader = self.shader
        shader['transform'].write(glm.mat4().to_bytes())
        shader['camera_matrix'].write(camera_matrix.to_bytes())
        shader['light'] = tuple(light)
        shader['tex'] = 0
        self.palette.use(0)
        # Skip chunks that are completely behind the camera.
        visible = [chunk for chunk in self.chunks.values() if chunk.gpu
                   and glm.dot(chunk.center - eye, forward) > -SIZE * 0.75 - 10]
        shader['is_ground'] = True
        for chunk in visible:
            chunk.ground.render()
        shader['is_ground'] = False
        for chunk in visible:
            if chunk.props:
                chunk.props.render()
