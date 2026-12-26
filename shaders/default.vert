#version 330 core

uniform mat4 transform;
uniform mat4 camera_matrix;
uniform mat4 light_matrix;

in vec3 vert_pos;
in vec3 vert_norm;
in vec2 vert_uv;

out vec3 frag_pos;
out vec3 frag_norm;
out vec2 frag_uv;
out vec4 light_pos;

void main() {
    vec4 world_pos = transform * vec4(vert_pos, 1.0);
    gl_Position = camera_matrix * world_pos;
    light_pos = light_matrix * world_pos;
    frag_pos = world_pos.xyz;
    frag_norm = mat3(transpose(inverse(transform))) * vert_norm;
    frag_uv = vert_uv;
}
