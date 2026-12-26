#version 330 core

const int MAX_POINTS = 16;
const float BANDS = 3.0; // cel shading steps from dark to fully lit

uniform sampler2D tex;

// Sun
uniform sampler2D shadow_map;
uniform vec3 light; // direction towards the sun
uniform float ambient = 0.4;
uniform float sun_strength = 0.8;

// Point lights
uniform int point_count = 0;
uniform vec4 point_places[MAX_POINTS]; // xyz = position, w = radius
uniform vec3 point_colors[MAX_POINTS];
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
    float bias = max(0.0003, 0.002 * (1.0 - incidence));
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
    float amount = cel(facing * fade * fade);
    if (amount <= 0.0)
        return vec3(0.0);
    return point_colors[i] * amount * point_visibility(i, normal);
}

void main() {
    vec3 normal = normalize(frag_norm);
    float diffuse = max(dot(normal, light), 0.0);

    vec3 total = vec3(ambient + sun_strength * cel(diffuse) * visibility(diffuse));
    for (int i = 0; i < point_count; i++)
        total += point_light(i, normal);

    f_color = vec4(texture(tex, frag_uv).rgb * total, 1.0);
}
