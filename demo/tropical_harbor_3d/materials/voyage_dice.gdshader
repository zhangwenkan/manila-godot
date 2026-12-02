shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

uniform vec4 flax : source_color = vec4(.70, .604, .468, 1.);
uniform bool cloth_enabled = false;
uniform sampler2D cloth_field : filter_linear, repeat_disable;
uniform vec2 cloth_half_size = vec2(3.28, 1.18);
uniform vec2 cloth_grid_size = vec2(41.0, 17.0);
varying vec3 cloth_position;

void vertex() {
    cloth_position = VERTEX;
    if (cloth_enabled) {
        vec2 unit = (VERTEX.xz + cloth_half_size) / (2.0 * cloth_half_size);
        if (all(greaterThanEqual(unit, vec2(0.0))) && all(lessThanEqual(unit, vec2(1.0)))) {
            // Texel centres correspond to the pinned physical grid nodes.
            vec2 sample_uv = (unit * (cloth_grid_size - vec2(1.0)) + vec2(.5)) / cloth_grid_size;
            vec3 response = textureLod(cloth_field, sample_uv, 0.0).rgb;
            VERTEX.y += response.x;
            NORMAL = normalize(vec3(NORMAL.x - response.y * NORMAL.y,
                                    NORMAL.y,
                                    NORMAL.z - response.z * NORMAL.y));
        }
    }
}

void fragment() {
    vec2 p = cloth_position.xz + cloth_position.y * vec2(.18, .77);
    // A coarser paired warp crosses a finer weft. Fade subpixel detail out
    // independently on each axis as the rim turns away from the camera.
    vec2 yarn = p * vec2(73.0, 115.0);
    yarn += .23 * sin(p.yx * vec2(5.1, 2.9)) + .14 * sin(p.yx * vec2(14.6, 9.8));
    vec2 grain = cos(yarn) * (1.0 - smoothstep(vec2(.75), vec2(3.0), fwidth(yarn)));
    float slub = sin(6.7*p.x + .42*sin(2.1*p.y)) * (.4 + .6*sin(p.y*1.2));
    float weave = .012*grain.x + .015*grain.y + .018*grain.x*grain.y;
    float rubbed = smoothstep(1.05,1.58,abs(p.y)) + smoothstep(3.2,3.78,abs(p.x));
    ALBEDO = flax.rgb * (.985 + .019*slub + weave) + vec3(.016,.013,.009)*rubbed;
    ROUGHNESS = .91 + .025*grain.y;
    SPECULAR = .18;
}
