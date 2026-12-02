shader_type canvas_item;
render_mode unshaded;

#include "res://character_preview/cinematic/carmen_orbit_path.gdshaderinc"

uniform sampler2D portrait : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D backdrop : hint_screen_texture, filter_linear, repeat_disable;
uniform vec4 tint : source_color;
uniform vec2 extent = vec2(106.0,112.0);
uniform float unit = 1.0;
uniform float padding = 22.0;
uniform float slant = 0.14054083; // tan(8 degrees), set by the roster tile for drawing and hit testing.
uniform vec2 portrait_fit = vec2(.88,.035);
uniform float selected = 0.0;
uniform float hovered = 0.0;
uniform float spring_motion = 0.0;
uniform float effect_time = 0.0;

float rounded_box(vec2 p, vec2 half_size, float radius) {
	vec2 q = abs(p) - half_size + vec2(radius);
	return length(max(q,vec2(0.0))) + min(max(q.x,q.y),0.0) - radius;
}

vec4 orbit_light(vec2 q, vec2 half_size, float radius, float d) {
	vec2 straight = half_size - vec2(radius);
	radius += ORBIT_CENTERLINE * unit;
	float quarter = straight.x + straight.y + radius * PI * 0.5;
	float path = orbit_progress(q, straight, radius, quarter);
	float phase = orbit_head(effect_time) - 0.20;
	float offset = fract(path - phase + 0.5) - 0.5;
	float segment = smoothstep(-0.255, -0.10, offset) * (1.0 - smoothstep(0.155, 0.225, offset));
	vec3 widths = (d - vec3(0.8, 1.6, 2.0)) / vec3(1.55, 2.9, 5.3);
	vec3 light = exp(-widths * widths);
	float opacity = min(segment * (0.55 * light.z + 0.66 * light.y), 1.0);
	vec3 gold = mix(vec3(1.0, 0.77, 0.10), vec3(1.0, 0.95, 0.65), segment * light.x);
	return vec4(gold, opacity * selected * smoothstep(-4.0, -1.25, d));
}

void fragment() {
	vec2 p = (UV-vec2(.5))*(extent+vec2(padding*2.0));
	float half_height = extent.y*.5-8.0*unit;
	vec2 half_size = vec2(extent.x*.5-unit-slant*half_height,half_height);
	vec2 q = vec2(p.x+slant*p.y,p.y);
	float radius = min(6.0*unit,half_size.x*.22);
	float distance = rounded_box(q,half_size,radius);
	float aa = max(fwidth(distance),.6);
	float coverage = 1.0-smoothstep(-aa,aa,distance);
	vec2 local = (q+half_size)/(half_size*2.0);
	float inner_edge = exp(-max(-distance,0.0)/(2.8*unit));
	vec2 refraction = normalize(q+vec2(.001))*inner_edge*1.5*unit*SCREEN_PIXEL_SIZE;
	vec2 screen_uv = SCREEN_UV-refraction;
	vec2 blur = SCREEN_PIXEL_SIZE*2.0*unit;
	vec3 behind = texture(backdrop,screen_uv).rgb*.5;
	behind += texture(backdrop,screen_uv+blur).rgb*.25;
	behind += texture(backdrop,screen_uv-blur).rgb*.25;
	vec3 glass = mix(behind,tint.rgb,.93);
	glass *= .88+.12*(1.0-local.y);
	float top_light = exp(-length((local-vec2(.28,.0))*vec2(1.1,1.0))*3.8);
	glass = mix(glass,vec3(1.0),top_light*.16);
	float sweep = exp(-pow((local.x*.7+local.y*.5-(.1+spring_motion*.8))/.16,2.0));
	glass = mix(glass,vec3(1.0),sweep*.055*selected);
	// Shear the frame and its mask; keep the face itself upright and undistorted.
	float portrait_width = min(extent.x,half_height*2.0)*portrait_fit.x;
	float portrait_x = portrait_width*portrait_fit.y;
	vec2 image_uv = vec2((p.x-portrait_x)/portrait_width+.5,
		(p.y-half_height-2.0*unit)/portrait_width+1.0);
	vec4 face = texture(portrait,clamp(image_uv,vec2(0.0),vec2(1.0)));
	face.a *= step(0.0,image_uv.x)*step(image_uv.x,1.0)*step(0.0,image_uv.y)*step(image_uv.y,1.0);
	face.rgb *= .9+.1*max(selected,hovered);
	vec3 color = mix(glass,face.rgb,face.a);
	float rim = 1.0-smoothstep((.75+.45*selected)*unit,(1.75+.65*selected)*unit,abs(distance));
	color = mix(color,vec3(1.0,.98,.91),rim*(.72+.25*selected+.06*hovered));

	float shadow_distance = rounded_box(q-vec2(0,3.0)*unit,half_size,radius);
	float shadow = (1.0-smoothstep(0.0,6.0*unit,shadow_distance))*.38*(1.0-coverage);
	float alpha = coverage + shadow;
	vec3 premultiplied = color * coverage;
	float d = distance / unit;
	if (selected > .001 && d > -4.0 && d < 16.0) {
		vec4 orbit = orbit_light(q, half_size, radius, d);
		premultiplied = mix(premultiplied, orbit.rgb, orbit.a);
		alpha += (1.0 - alpha) * orbit.a;
	}
	COLOR = vec4(premultiplied/max(alpha,.001),clamp(alpha,0.0,1.0));
}
