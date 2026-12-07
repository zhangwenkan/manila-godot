shader_type canvas_item;
render_mode unshaded;

uniform vec2 hand = vec2(-900.0);
uniform vec2 head = vec2(-900.0);
uniform vec2 reach = vec2(0.0);
uniform float gesture = 0.0;
uniform vec2 turn_head = vec2(-900.0);

void fragment() {
    vec2 px = UV * vec2(1678.0, 937.0);
    float wrist = 1.0 - smoothstep(0.0, 1.0, length((px-hand)/vec2(57.,47.)));
    float lean = 1.0 - smoothstep(0.0, 1.0, length((px-head)/vec2(79.,91.)));
    float breath = 1.0 - smoothstep(0.0, 1.0, length((px-turn_head)/vec2(68.,79.)));
    vec2 movement = reach * (wrist + lean*.30) * gesture;
    movement.y -= breath * (0.7 - 0.7*cos(TIME*2.4));
    vec4 art = texture(TEXTURE, UV - movement / vec2(1678.0, 937.0));
    float shade = .40 * (1.0-smoothstep(0., .22, UV.y)) + .66*smoothstep(.81,1.,UV.y);
    COLOR = vec4(art.rgb * (1.0-shade), art.a) * COLOR.a;
}
