shader_type spatial;
render_mode world_vertex_coords;
uniform sampler2D surface_color : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D surface_normal : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D surface_roughness : filter_linear_mipmap_anisotropic;
uniform float live_time = 0.0;
uniform float wind_strength = 0.75;
void vertex() {
    // All turns, the hitch and the contact shoulder above 1.20 m stay fixed.
    float fall = clamp((1.20 - VERTEX.y) / 0.65, 0.0, 1.0);
    float w = fall * fall * (3.0 - 2.0 * fall);
    float drift = sin(live_time * 1.17 - fall * 0.85 + 0.7);
    float secondary = sin(live_time * 2.03 - fall * 1.3);
    float amount = w * wind_strength * (0.020 * drift + 0.005 * secondary);
    VERTEX += vec3(-0.643, 0.0, 0.766) * amount;
    VERTEX.y += w * 0.0018 * drift * drift;
}
void fragment() {
    ALBEDO = texture(surface_color, UV).rgb;
    NORMAL_MAP = texture(surface_normal, UV).rgb;
    NORMAL_MAP_DEPTH = 1.0;
    ROUGHNESS = texture(surface_roughness, UV).g;
    SPECULAR = 0.25;
}
