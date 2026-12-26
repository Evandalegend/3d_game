#version 330 core

out vec2 frag_uv;

// One triangle that covers the whole window, no buffers needed.
void main() {
    frag_uv = vec2(gl_VertexID == 1 ? 2.0 : 0.0, gl_VertexID == 2 ? 2.0 : 0.0);
    gl_Position = vec4(frag_uv * 2.0 - 1.0, 0.0, 1.0);
}
