#version 330 core

uniform mat4 camera_matrix;
uniform vec3 center;
in vec3 vert_pos;

void main() {
    gl_Position = camera_matrix * vec4(center + vert_pos, 1.0);
}
