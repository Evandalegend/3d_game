#version 330 core

uniform mat4 light_matrix;
uniform mat4 transform;

in vec3 vert_pos;

void main() {
    gl_Position = light_matrix * transform * vec4(vert_pos, 1.0);
}
