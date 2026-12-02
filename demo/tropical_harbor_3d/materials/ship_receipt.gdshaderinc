// xy stores the water contact position, z its age, w its visibility.
uniform vec4 dice_receipts[3];
uniform vec2 receipt_directions[3];

vec3 receipt_water(vec2 point) {
    vec3 result = vec3(0.0);
    for (int i = 0; i < 3; i++) {
        float age = dice_receipts[i].z;
        if (age < 0.0 || age >= .84 || dice_receipts[i].w < .5) { continue; }
        vec2 stern = receipt_directions[i];
        vec2 right = vec2(stern.y, -stern.x);
        vec2 delta = point - dice_receipts[i].xy;
        vec2 local = vec2(dot(delta, right), dot(delta, stern));
        vec2 radii = vec2(.93, 2.35) + age * 1.65;
        float distance = length(local / radii) - 1.0;
        distance += .006 * sin(local.x * 5.8 + local.y * 4.3);
        float envelope = smoothstep(0.0, .07, age) * (1.0 - smoothstep(.22, .84, age));
        float breakup = .68 + .18 * sin(local.x * 4.7 + local.y * 3.1) + .14 * cos(local.y * 7.3 - local.x);
        float crest = exp(-distance * distance * 1100.0) * envelope * breakup;
        float slope = sin(distance * 42.0) * exp(-distance * distance * 170.0) * envelope * .035;
        vec2 radial = normalize(local / radii + vec2(.0001));
        result.xy += (right * radial.x + stern * radial.y) * slope;
        result.z = max(result.z, crest * .32);
    }
    return result;
}
