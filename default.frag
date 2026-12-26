#version 330 core

uniform sampler2D tex;
uniform sampler2D shadow_map;
uniform vec3 light;

out vec4 f_color;
in vec2 frag_uv;
in vec3 frag_norm;
in vec4 light_pos;

float visibility(float incidence) {
    vec3 p = light_pos.xyz / light_pos.w * 0.5 + 0.5;
    if (any(lessThan(p, vec3(0))) || any(greaterThan(p, vec3(1))))
        return 1.0;

    // Offset grazing surfaces to avoid self-shadowing.
    float bias = max(0.0003, 0.002 * (1.0 - incidence));
    return step(p.z - bias, texture(shadow_map, p.xy).r);
}

void main() {
    vec3 color = texture(tex, frag_uv).rgb;
    float diffuse = max(dot(normalize(frag_norm), light), 0.0);
    f_color = vec4(color * (0.4 + 0.8 * diffuse * visibility(diffuse)), 1.0);
}
