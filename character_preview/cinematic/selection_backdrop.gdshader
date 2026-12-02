shader_type canvas_item;
render_mode unshaded;

uniform vec4 accent : source_color = vec4(1.0, 0.44, 0.12, 1.0);
uniform bool static_portrait = false;
uniform bool compact = false;
uniform float film_bottom = 0.66;
uniform bool jack_showcase = false;
uniform float jack_focus = 0.0;

void fragment() {
	vec2 uv = UV;
	vec2 px = FRAGCOORD.xy;
	float foot = compact ? smoothstep(film_bottom*2.0/3.0, film_bottom, uv.y) : 0.88 * smoothstep(0.70, 0.99, uv.y);
	float top = 0.32 * (1.0 - smoothstep(0.0, 0.17, uv.y));
	float dots = 1.0-smoothstep(.34, .79, length(fract(mat2(vec2(.94,.34),vec2(-.34,.94))*px/6.2)-vec2(.5)));
	vec3 ink = mix(vec3(.073,.068,.075), accent.rgb * .19, .45);
	if (static_portrait) {
		float glow = 1.0 - smoothstep(.02,.94,distance(uv,vec2(.76,.42)));
		float sweep = smoothstep(.40,.403,uv.x+.24*uv.y) * .035;
		vec3 shade = mix(ink*.8, accent.rgb*.80, .12 + .83*glow + sweep);
		shade += vec3(dots*.024*glow);
		COLOR = vec4(shade,1.0);
	} else if (jack_showcase) {
		float left = 1.0 - smoothstep(0.02, 0.62, uv.x);
		float lower = smoothstep(0.66, 1.0, uv.y);
		float crown = (1.0 - smoothstep(0.0, 0.23, uv.y)) * 0.45;
		float identity = compact ? smoothstep(0.40, 0.79, uv.y) * 0.60 : left * mix(0.39, 0.74, jack_focus);
		float shadow = max(max(identity, lower * 0.94), crown);
		COLOR = vec4(mix(vec3(0.055,0.027,0.017), vec3(0.19,0.068,0.025), left * (1.0-lower)),shadow);
	} else {
		COLOR = vec4(ink,max(top,foot));
	}
}
