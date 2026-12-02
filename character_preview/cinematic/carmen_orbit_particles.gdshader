shader_type canvas_item;
render_mode unshaded;

#include "res://character_preview/cinematic/carmen_orbit_path.gdshaderinc"

uniform vec2 extent;
uniform float unit;
uniform float slant;
uniform float effect_time;
uniform float selected;
uniform float pool_size = 24.0;

varying float opacity;
varying float star;

void vertex() {
	// Each quad has its own birth time. Reuse a slot only after its particle dies.
	const float rate = 18.0;
	float slot = float(INSTANCE_ID);
	float birth_id = floor((effect_time * rate - slot) / pool_size) * pool_size + slot;
	vec2 seed = fract(sin((birth_id + 0.5) * vec2(12.9898, 4.1414)) * 4375.5453);
	float birth = (birth_id + 0.65 * seed.y) / rate;
	float age = max(0.0, effect_time - birth);
	float life = clamp(age / mix(0.62, 1.20, seed.x), 0.0, 1.0);
	opacity = selected * smoothstep(0.0, 0.06, life) * (1.0 - smoothstep(0.32, 1.0, life));
	if (birth_id < 0.0 || life >= 1.0) {
		opacity = 0.0;
	}
	star = step(0.78, seed.y);
	// Integrate an initial 40% of the head speed with exponential drag.
	float drift = 1.0 - exp(-2.6 * age);
	float path = orbit_head(birth) + (0.40 / ORBIT_PERIOD) * drift / 2.6;
	float half_height = extent.y * 0.5 - 8.0 * unit;
	vec2 half_size = vec2(extent.x * 0.5 - unit - slant * half_height, half_height);
	float radius = min(6.0 * unit, half_size.x * 0.22);
	float outward = drift * mix(0.5, 10.0, seed.y * seed.y) * unit;
	vec2 center = orbit_position(path, half_size - vec2(radius), radius + ORBIT_CENTERLINE * unit, outward);
	center.x -= slant * center.y;
	float diameter = mix(3.5, 6.6, seed.x) + 2.5 * star;
	VERTEX = center + VERTEX * diameter * unit;
}

void fragment() {
	vec2 p = (UV - vec2(0.5)) * 2.0;
	float r2 = dot(p, p);
	float spot = exp(-8.0 * r2);
	float arms = exp(-8.0 * min(abs(p.x), abs(p.y)) - 3.2 * max(abs(p.x), abs(p.y)));
	float core = max(spot, arms * star);
	float alpha = (core + 0.24 * exp(-3.5 * r2)) * (1.0 - smoothstep(0.65, 1.0, r2));
	COLOR = vec4(mix(vec3(1.0, 0.73, 0.14), vec3(1.0, 0.98, 0.77), core), min(alpha, 1.0) * opacity);
}
