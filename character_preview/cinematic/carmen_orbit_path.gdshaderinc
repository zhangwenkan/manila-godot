const float ORBIT_PERIOD = 4.0;
const float ORBIT_CENTERLINE = 1.3; // Distance outside the glass contour in tile units.

float orbit_head(float seconds) {
	return fract(seconds / ORBIT_PERIOD + 0.31);
}

// Mirror the top-right quadrant to cover four straight sides and four arcs.
// Zero is the top midpoint. Both directions below use clockwise arc length.
float orbit_progress(vec2 q, vec2 straight, float radius, float quarter) {
	vec2 corner = abs(q) - straight;
	float along;
	if (corner.x <= 0.0) {
		along = abs(q.x);
	} else if (corner.y <= 0.0) {
		along = quarter - abs(q.y);
	} else {
		along = straight.x + radius * atan(corner.x, corner.y);
	}
	if (q.y > 0.0) {
		along = 2.0 * quarter - along;
	}
	return fract((q.x < 0.0 ? -along : along) / (4.0 * quarter));
}

vec2 orbit_position(float progress, vec2 straight, float radius, float outward) {
	float quadrant = fract(progress) * 4.0;
	bool bottom = quadrant >= 1.0 && quadrant < 3.0;
	float quarter = straight.x + straight.y + radius * PI * 0.5;
	bool reverse = mod(floor(quadrant), 2.0) > 0.5;
	float along = (reverse ? 1.0 - fract(quadrant) : fract(quadrant)) * quarter;
	vec2 pos;
	vec2 normal;
	if (along < straight.x) {
		normal = vec2(0.0, -1.0);
		pos = vec2(along, -straight.y - radius);
	} else if (along > quarter - straight.y) {
		normal = vec2(1.0, 0.0);
		pos = vec2(straight.x + radius, along - quarter);
	} else {
		float angle = (along - straight.x) / radius;
		normal = vec2(sin(angle), -cos(angle));
		pos = vec2(straight.x, -straight.y) + radius * normal;
	}
	return (pos + outward * normal) * vec2(quadrant < 2.0 ? 1.0 : -1.0, bottom ? -1.0 : 1.0);
}
