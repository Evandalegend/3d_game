#version 330 core

uniform mat4 transform;
uniform mat4 proj_view;

in vec3 vert_pos;
in vec3 vert_norm;
in vec2 vert_uv;
out vec3 frag_norm;
out vec2 frag_uv;

void main() {
    vec4 transformed_pos = transform * vec4(vert_pos, 1.0);
    gl_Position = proj_view * transformed_pos;
    frag_norm = mat3(transpose(inverse(transform))) * vert_norm;
    frag_uv = vert_uv;
}