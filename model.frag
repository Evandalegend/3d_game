#version 330

uniform sampler2D tex;
uniform vec3 light;

out vec4 f_color;
in vec2 frag_uv;
in vec3 frag_norm;

void main() {
    vec4 tex_color = texture(tex, frag_uv);
    float light_strength = min(max(dot(normalize(frag_norm), light), 0.0) * 2.0, 1.0);
    f_color = vec4(tex_color.rgb * (light_strength * 0.8 + 0.4), 1.0);
}