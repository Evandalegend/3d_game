#version 330 core

const int MAX_POINTS = 16;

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

in vec3 frag_pos;
in vec3 frag_norm;
in vec2 frag_uv;
in vec4 light_pos;

out vec4 f_color;

// 1 in sunlight, 0 in shadow.
float visibility(float incidence) {
    vec3 p = light_pos.xyz / light_pos.w * 0.5 + 0.5;
    if (any(lessThan(p, vec3(0))) || any(greaterThan(p, vec3(1))))
        return 1.0;

    // Offset grazing surfaces to avoid self-shadowing.
    float bias = max(0.0003, 0.002 * (1.0 - incidence));
    return step(p.z - bias, texture(shadow_map, p.xy).r);
}

vec3 point_light(int i, vec3 normal) {
    vec3 offset = point_places[i].xyz - frag_pos;
    float dist = length(offset);
    // Fade smoothly to exactly zero at the light's radius.
    float fade = max(1.0 - pow(dist / point_places[i].w, 2.0), 0.0);
    float facing = max(dot(normal, offset / max(dist, 0.0001)), 0.0);
    return point_colors[i] * facing * fade * fade;
}

void main() {
    vec3 normal = normalize(frag_norm);
    float diffuse = max(dot(normal, light), 0.0);

    vec3 total = vec3(ambient + sun_strength * diffuse * visibility(diffuse));
    for (int i = 0; i < point_count; i++)
        total += point_light(i, normal);

    f_color = vec4(texture(tex, frag_uv).rgb * total, 1.0);
}
