#version 330 core

const int MAX_POINTS = 16;
const float BANDS = 3.0; // cel shading steps from dark to fully lit

uniform sampler2D tex;
uniform bool is_ground = false; // paint grass and roads instead of using tex

// Fades far things into the sky
uniform vec3 eye;
uniform vec3 sky;
const float FOG_START = 90.0;
const float FOG_END = 155.0;

// Sun
uniform sampler2D shadow_map;
uniform vec3 light; // direction towards the sun
uniform float ambient = 0.4;
uniform float sun_strength = 0.8;

// Point lights
uniform int point_count = 0;
uniform vec4 point_places[MAX_POINTS]; // xyz = position, w = radius
uniform vec3 point_colors[MAX_POINTS];
uniform vec4 point_aims[MAX_POINTS]; // xyz = beam direction, w = cosine of its spread, -2 for no beam
uniform sampler2D point_shadows; // a row per light, a column per direction
uniform float point_shadow_tile = 1.0; // width of one square, in texels

in vec3 frag_pos;
in vec3 frag_norm;
in vec2 frag_uv;
in vec4 light_pos;

out vec4 f_color;

// Snap smooth lighting to flat steps for a cel shaded look.
float cel(float amount) {
    return floor(amount * BANDS + 0.5) / BANDS;
}

// 1 in sunlight, 0 in shadow.
float visibility(float incidence) {
    vec3 p = light_pos.xyz / light_pos.w * 0.5 + 0.5;
    if (any(lessThan(p, vec3(0))) || any(greaterThan(p, vec3(1))))
        return 1.0;

    // Offset grazing surfaces to avoid self-shadowing.
    float bias = max(0.0003, 0.0015 * (1.0 - incidence));
    return step(p.z - bias, texture(shadow_map, p.xy).r);
}

// 1 if point light i can see this surface, 0 in shadow.
float point_visibility(int i, vec3 normal) {
    vec3 ray = frag_pos - point_places[i].xyz;
    vec3 size = abs(ray);
    // Lift off the surface by about a texel to avoid self-shadowing.
    float texel = 2.0 * max(size.x, max(size.y, size.z)) / point_shadow_tile;
    ray += normal * (1.5 * texel + 0.002);
    size = abs(ray);

    // Pick the direction this ray falls in. Matches PointShadowMap.FACES.
    float depth, column;
    vec2 uv;
    if (size.x >= size.y && size.x >= size.z) {
        depth = size.x;
        column = ray.x > 0.0 ? 0.0 : 1.0;
        uv = vec2(sign(ray.x) * ray.z, ray.y);
    } else if (size.y >= size.z) {
        depth = size.y;
        column = ray.y > 0.0 ? 2.0 : 3.0;
        uv = vec2(sign(ray.y) * ray.x, ray.z);
    } else {
        depth = size.z;
        column = ray.z > 0.0 ? 4.0 : 5.0;
        uv = vec2(-sign(ray.z) * ray.x, ray.y);
    }

    // Stay inside this square so neighbours never bleed in.
    vec2 texels = clamp((uv / depth * 0.5 + 0.5) * point_shadow_tile, 0.5, point_shadow_tile - 0.5);
    vec2 corner = vec2(column, i) * point_shadow_tile;
    float stored = texture(point_shadows, (corner + texels) / vec2(textureSize(point_shadows, 0))).r;

    // Turn the stored depth back into a distance; near is 1% of the radius.
    float nearest = 0.02 * point_places[i].w / (1.01 - 0.99 * (stored * 2.0 - 1.0));
    return step(depth, nearest);
}

vec3 point_light(int i, vec3 normal) {
    vec3 offset = point_places[i].xyz - frag_pos;
    float dist = length(offset);
    // Fade smoothly to exactly zero at the light's radius.
    float fade = max(1.0 - pow(dist / point_places[i].w, 2.0), 0.0);
    float facing = max(dot(normal, offset / max(dist, 0.0001)), 0.0);
    float bright = facing * fade * fade;
    vec4 aim = point_aims[i];
    if (aim.w > -1.5) {
        // Low beams only graze the road, so anything facing them at all counts as lit.
        float middle = smoothstep(aim.w, mix(aim.w, 1.0, 0.6), dot(-offset / max(dist, 0.0001), aim.xyz));
        bright = min(facing * 40.0, 1.0) * fade * middle;
    }
    float amount = cel(bright);
    if (amount <= 0.0)
        return vec3(0.0);
    return point_colors[i] * amount * point_visibility(i, normal);
}

// Paint the ground. On it, frag_uv holds the distance to the nearest road of
// each family: x for roads along z, y for roads along x.
vec3 ground_color() {
    vec2 away = abs(frag_uv);
    float road = min(away.x, away.y);
    if (road > 4.7) {
        float patches = sin(frag_pos.x * 0.21 + 2.0 * sin(frag_pos.z * 0.13)) + sin(frag_pos.z * 0.17);
        return patches > 0.4 ? vec3(0.40, 0.58, 0.27) : vec3(0.35, 0.53, 0.25);
    }
    if (road > 4.0)
        return vec3(0.52, 0.47, 0.38);

    bool crossing = max(away.x, away.y) < 5.0;
    float along = away.x < away.y ? frag_pos.z : frag_pos.x;
    bool dash = road < 0.1 && mod(along, 6.0) < 3.0;
    bool edge = road > 3.6 && road < 3.75;
    if (!crossing && (dash || edge))
        return vec3(0.82, 0.80, 0.70);
    return vec3(0.27, 0.27, 0.30);
}

void main() {
    vec3 normal = normalize(frag_norm);
    float diffuse = max(dot(normal, light), 0.0);

    vec3 total = vec3(ambient + sun_strength * cel(diffuse) * visibility(diffuse));
    for (int i = 0; i < point_count; i++)
        total += point_light(i, normal);

    vec3 color = is_ground ? ground_color() : texture(tex, frag_uv).rgb;
    float fog = smoothstep(FOG_START, FOG_END, distance(frag_pos, eye));
    f_color = vec4(mix(color * total, sky, fog), 1.0);
}
