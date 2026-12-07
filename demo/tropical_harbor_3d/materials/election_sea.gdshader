shader_type spatial;
render_mode unshaded;
varying vec3 world_position;
float hash(vec2 point) {
    return fract(sin(dot(point,vec2(127.1,311.7)))*43758.5453);
}
float noise(vec2 point) {
    vec2 cell = floor(point);
    vec2 blend = fract(point);
    blend = blend*blend*(3.0-2.0*blend);
    return mix(mix(hash(cell),hash(cell+vec2(1,0)),blend.x),mix(hash(cell+vec2(0,1)),hash(cell+vec2(1,1)),blend.x),blend.y);
}
void vertex() {
    world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
    vec2 point = world_position.xz*vec2(.35,2.5)+vec2(TIME*.025,TIME*.04);
    float blend = noise(point)*.65+noise(point*2.3)*.35;
    ALBEDO = mix(vec3(.085,.12,.115),vec3(.20,.265,.245),blend);
}
