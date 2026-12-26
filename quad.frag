#version 330 core

uniform sampler2D tex;

out vec4 f_color;
in vec3 frag_pos;
in vec2 frag_uv;

void main() {
    vec4 tex_color = texture(tex,frag_uv);
    f_color = vec4(tex_color.rgb,1.0);
}