shader_type spatial;
render_mode unshaded, cull_front, shadows_disabled;

uniform float width = 0.0013;

void vertex() {
    VERTEX += NORMAL * width;
}

void fragment() {
    ALBEDO = vec3(0.105, 0.070, 0.044);
}
