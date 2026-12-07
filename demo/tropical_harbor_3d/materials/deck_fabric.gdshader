shader_type spatial;
render_mode world_vertex_coords;
uniform sampler2D surface_color : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D surface_normal : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D surface_roughness : filter_linear_mipmap_anisotropic;
uniform float live_time = 0.0;
uniform float wind_strength = 0.75;
void vertex() {
    // Blender-authored weights: the supported saddle stays fixed.
    float w = COLOR.r;
    float across = COLOR.g;
    float swell = sin(live_time * 1.8 - w * 3.8 + across * 1.6);
    float ripple = sin(live_time * 4.6 - w * 7.2 - across * 3.1);
    float bend = w * (0.033 + wind_strength * (0.026 * swell + 0.006 * ripple));
    VERTEX += vec3(-0.643, 0.0, 0.766) * bend;
    VERTEX.y += w * 0.006 * (1.0 + swell);
}
void fragment() {
    vec3 geometric = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
    if (dot(geometric, NORMAL) < 0.0) { geometric = -geometric; }
    NORMAL = geometric;
    ALBEDO = texture(surface_color, UV).rgb;
    NORMAL_MAP = texture(surface_normal, UV).rgb;
    NORMAL_MAP_DEPTH = 0.42;
    ROUGHNESS = texture(surface_roughness, UV).g;
    SPECULAR = 0.23;
}
