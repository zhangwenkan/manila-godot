shader_type spatial;
uniform float live_time = 0.0;
uniform float wind_strength = 0.75;
varying vec3 world_position;
float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7))) * 43758.5453); }
float noise(vec2 p) {
    vec2 cell = floor(p);
    vec2 q = fract(p); q = q*q*(3.0-2.0*q);
    return mix(mix(hash(cell),hash(cell+vec2(1,0)),q.x),mix(hash(cell+vec2(0,1)),hash(cell+vec2(1,1)),q.x),q.y);
}
float wave_height(vec2 p) {
    vec2 drift = vec2(-0.643,0.766) * live_time;
    return noise(p*1.6-drift*0.24)*0.055 + noise(p*4.8-drift*0.45)*0.012;
}
void vertex() {
    world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
    vec2 p = world_position.xz;
    // Broad swells and crossing small ripples, sharing the deck's wind direction.
    vec2 a = vec2(-0.643, 0.766) * 2.35;
    vec2 b = vec2(0.25, 0.969) * 4.7;
    vec2 c = vec2(-0.78, 0.625) * 21.0;
    vec2 d = vec2(-0.43, 0.903) * 34.0;
    float pa = dot(p, a) - live_time * 1.05;
    float pb = dot(p, b) - live_time * 1.48 + 1.3;
    float pc = dot(p, c) - live_time * 3.15 + sin(pa) * 1.7 + sin(p.x * 1.3 + p.y * 0.7);
    float pd = dot(p, d) - live_time * 4.0 + sin(pb) * 1.4;
    float ac = 1.0 - smoothstep(0.65, 2.6, length(fwidth(p)) * 21.0);
    float ad = 1.0 - smoothstep(0.65, 2.6, length(fwidth(p)) * 34.0);
    float h = wave_height(p);
    vec2 slope = vec2(wave_height(p+vec2(.02,0))-h,wave_height(p+vec2(0,.02))-h)/.02;
    slope += a * (0.012 * cos(pa)) + b * (0.005 * cos(pb));
    slope += c * (0.0013 * cos(pc) * ac) + d * (0.0006 * cos(pd) * ad);
    vec3 surface_normal = normalize(vec3(-slope.x, 1.0, -slope.y));
    NORMAL = normalize(mat3(VIEW_MATRIX) * surface_normal);
    float swell = 0.5 + 0.29 * sin(pa) + 0.18 * sin(pb);
    float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
    ALBEDO = mix(vec3(0.095, 0.155, 0.155), vec3(0.14, 0.215, 0.205), swell);
    ALBEDO += vec3(0.05, 0.065, 0.065) * fresnel;
    ROUGHNESS = 0.39 + 0.055 * (1.0 - wind_strength);
    SPECULAR = 0.42;
}
