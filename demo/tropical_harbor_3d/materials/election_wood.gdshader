shader_type spatial;
uniform vec4 dark_color : source_color;
uniform vec4 light_color : source_color;
varying vec3 grain;
float hash(vec3 p) { return fract(sin(dot(p, vec3(127.1,311.7,74.7))) * 43758.5453); }
float noise(vec3 p) {
    vec3 i=floor(p), f=fract(p);
    f=f*f*(3.0-2.0*f);
    return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);
}
void vertex() { grain=COLOR.rgb; }
void fragment() {
    vec3 p=grain*vec3(4.4,49.4,15.2);
    float n=noise(p)*.72+noise(p*2.1)*.20+noise(p*5.0)*.08;
    ALBEDO=mix(dark_color.rgb,light_color.rgb,.24+.52*smoothstep(.2,.8,n));
    ROUGHNESS=.76;
    SPECULAR=.2;
}
