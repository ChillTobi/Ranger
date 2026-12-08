"""GLSL shaders. One lighting model is shared by every world shader:
sun + soft shadow map + cloud shadows + sky/ground ambient + one point light (camp fire),
distance fog, filmic tone mapping. Colours are lit in linear space."""
from panda3d.core import Shader

BONE_COUNT = 20
BONE4_COUNT = 48               # the joints of a model from a file (glbmodel.py); four to a vertex
CLOUD_HEIGHT = 420.0

HEADER = """#version 330
#define BONE_COUNT %d
#define BONE4_COUNT %d
#define CLOUD_H %.1f
""" % (BONE_COUNT, BONE4_COUNT, CLOUD_HEIGHT)

UNIFORMS = """
uniform vec3 u_sun_dir;        // unit vector towards the sun
uniform vec3 u_sun_color;
uniform vec3 u_amb_sky;
uniform vec3 u_amb_ground;
uniform vec4 u_fog;            // rgb colour, a density
uniform vec3 u_cam_pos;
uniform float u_time;
uniform float u_exposure;
uniform mat4 u_shadow_mat;
uniform sampler2DShadow u_shadow_tex;
uniform vec4 u_shadow_params;  // x: 1 / map size, y: enabled, z: fade start, w: fade end
uniform vec4 u_shadow_bias;    // x: normal offset in metres, y: depth bias
uniform sampler2D u_noise_tex;
uniform vec4 u_cloud;          // xy: scroll, z: 1 / tile size, w: coverage threshold
uniform vec4 u_plight_pos;     // camp fire: xyz position, w radius
uniform vec3 u_plight_color;
uniform vec4 u_plight2_pos;    // the fire in the tower
uniform vec3 u_plight2_color;
uniform vec4 u_plight3_pos;    // the flare in the ranger's hand
uniform vec3 u_plight3_color;
uniform vec4 u_sunpos;         // where the sun really is (xyz), w: how much of it shows
uniform vec4 u_moonpos;        // the same for the moon
uniform vec4 u_skyfx;          // x: night (stars), y: glow of dawn and dusk
uniform vec4 u_clip;           // world space clip plane (reflection pass)
uniform vec4 u_water;          // x: water level, y: 1 when the camera is under water
uniform vec4 u_wind;           // xy: direction * strength
uniform vec3 u_sky_zenith;
uniform vec3 u_sky_horizon;
uniform vec4 u_cave_a;         // the bear's cave: xyz its mouth, w how wide the dark is
uniform vec4 u_cave_b;         // xyz its back, w how much light is left there
uniform vec4 u_mine_a;         // the same for the old mine
uniform vec4 u_mine_b;
"""

# ---------------------------------------------------------------------------- shared functions
LIGHTING = """
float cloud_density(vec2 uv) {
    float a = texture(u_noise_tex, uv).r;
    float b = texture(u_noise_tex, uv * 2.9 + vec2(0.37, 0.11) + u_cloud.xy * 0.6).g;
    float c = texture(u_noise_tex, uv * 9.0 + u_cloud.xy * 1.7).a;
    return a * 0.66 + b * 0.27 + c * 0.07;
}

float cloud_cover(vec2 uv) {
    return smoothstep(u_cloud.w, u_cloud.w + 0.16, cloud_density(uv));
}

float cloud_shadow(vec3 wpos) {
    vec2 uv = (wpos.xy + u_sun_dir.xy / max(u_sun_dir.z, 0.25) * CLOUD_H) * u_cloud.z + u_cloud.xy;
    return 1.0 - 0.62 * cloud_cover(uv);
}

float shadow_factor(vec3 wpos, vec3 n) {
    if (u_shadow_params.y < 0.5) return 1.0;
    float dist = distance(wpos, u_cam_pos);
    float fade = clamp((u_shadow_params.w - dist) / (u_shadow_params.w - u_shadow_params.z), 0.0, 1.0);
    if (fade <= 0.0) return 1.0;
    vec4 sc = u_shadow_mat * vec4(wpos + n * u_shadow_bias.x, 1.0);
    float ref = sc.z - u_shadow_bias.y;
    float t = u_shadow_params.x;
    float s = 0.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            s += texture(u_shadow_tex, vec3(sc.xy + vec2(x, y) * t * 1.25, ref));
        }
    }
    return mix(1.0, s / 9.0, fade);
}

vec3 sky_base(vec3 d) {
    float h = clamp(d.z, 0.0, 1.0);
    vec3 c = mix(u_sky_horizon, u_sky_zenith, pow(h, 0.55));
    float sd = max(dot(d, u_sun_dir), 0.0);
    c += u_sun_color * (pow(sd, 5.0) * 0.035 + pow(sd, 48.0) * 0.12);
    return c;
}

vec3 apply_fog(vec3 c, vec3 wpos) {
    vec3 v = wpos - u_cam_pos;
    float d = length(v);
    float f = 1.0 - exp(-d * u_fog.a);
    float sd = max(dot(v / max(d, 0.001), u_sun_dir), 0.0);
    vec3 fc = u_fog.rgb + u_sun_color * pow(sd, 6.0) * 0.04 * (1.0 - u_water.y);
    return mix(c, fc, f);
}

vec3 tonemap(vec3 c) {
    c *= u_exposure;
    c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14);
    return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
}

// light below the water surface is absorbed (red first)
vec3 water_absorb(vec3 c, vec3 wpos) {
    float d = max(u_water.x - wpos.z, 0.0) * (1.0 - u_water.y);
    return c * exp(-d * vec3(0.75, 0.32, 0.26));
}

vec3 fire_light(vec4 pos, vec3 color, vec3 wpos, vec3 n) {
    vec3 lp = pos.xyz - wpos;
    float ld = length(lp);
    float att = clamp(1.0 - ld / pos.w, 0.0, 1.0);
    return color * att * att * max(dot(n, lp / max(ld, 0.001)) * 0.6 + 0.4, 0.0);
}

// Under the rock of the cave there is no sun and little sky, whatever the shadow setting is:
// the light of day falls off from the mouth to the back. Fire and flare are not touched by this.
float tunnel_light(vec3 wpos, vec4 a, vec4 b) {
    vec3 ab = b.xyz - a.xyz;
    float t = clamp(dot(wpos - a.xyz, ab) / dot(ab, ab), 0.0, 1.0);
    float d = distance(wpos, a.xyz + ab * t);
    float inside = 1.0 - smoothstep(a.w * 0.70, a.w * 1.10, d);
    return 1.0 - inside * mix(0.45, 1.0 - b.w, smoothstep(0.0, 0.75, t));
}

float cave_light(vec3 wpos) {
    return tunnel_light(wpos, u_cave_a, u_cave_b) * tunnel_light(wpos, u_mine_a, u_mine_b);
}

vec3 shade(vec3 albedo, vec3 n, vec3 wpos, float wrap, float trans) {
    float ndl = dot(n, u_sun_dir);
    float diff = clamp((ndl + wrap) / (1.0 + wrap), 0.0, 1.0);
    float cave = cave_light(wpos);
    float sh = shadow_factor(wpos, n) * cloud_shadow(wpos) * cave;
    vec3 light = u_sun_color * diff * sh;
    if (trans > 0.0) {
        vec3 v = normalize(wpos - u_cam_pos);
        float back = pow(clamp(dot(v, u_sun_dir), 0.0, 1.0), 3.0);
        light += u_sun_color * back * trans * sh;
    }
    light += mix(u_amb_ground, u_amb_sky, n.z * 0.5 + 0.5) * cave;
    light += fire_light(u_plight_pos, u_plight_color, wpos, n);
    light += fire_light(u_plight2_pos, u_plight2_color, wpos, n);
    light += fire_light(u_plight3_pos, u_plight3_color, wpos, n);
    return water_absorb(albedo * light, wpos);
}
"""

WIND = """
vec3 wind_offset(vec3 wp, float w) {
    float ph = wp.x * 0.07 + wp.y * 0.09;
    float gust = sin(u_time * 0.9 + ph) * 0.6 + sin(u_time * 2.3 + ph * 2.7) * 0.3 + 0.35;
    float flutter = sin(u_time * 6.5 + wp.x * 2.9 + wp.y * 3.3 + wp.z * 2.1) * 0.14;
    vec2 d = u_wind.xy * (gust + flutter) * w;
    return vec3(d, -length(d) * 0.18);
}
"""

# ---------------------------------------------------------------------------- world geometry
MAIN_VS = """
uniform mat4 p3d_ViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
#ifdef SKINNED
#ifdef SKIN4
uniform mat4 bones4[BONE4_COUNT];
in vec4 joints;                // a model from a file: four joints, and how much each one pulls
in vec4 weights;
#else
uniform mat4 bones[BONE_COUNT];
in vec4 skin;
#endif
out vec3 v_bind;               // where this piece of skin is in the body as it was built
#endif
#ifdef GRASS
uniform vec4 u_grass;          // x: fade start, y: fade end, z: height that alpha 1 stands for
uniform vec4 u_bare[4];        // xy: a place where no grass stands (a fire place), z: how far around it
#endif
out vec3 v_wpos;
out vec3 v_normal;
out vec4 v_color;
out vec2 v_uv;

void main() {
    vec4 pos = p3d_Vertex;
    vec3 nrm = p3d_Normal;
#ifdef SKINNED
    v_bind = p3d_Vertex.xyz;
#ifdef SKIN4
    mat4 sm = bones4[int(joints.x + 0.5)] * weights.x + bones4[int(joints.y + 0.5)] * weights.y
            + bones4[int(joints.z + 0.5)] * weights.z + bones4[int(joints.w + 0.5)] * weights.w;
#else
    int j0 = int(skin.x + 0.5);
    int j1 = int(skin.y + 0.5);
    mat4 sm = bones[j0] * skin.z + bones[j1] * (1.0 - skin.z);
#endif
    pos = sm * pos;
    nrm = mat3(sm) * nrm;
#endif
    vec4 wp = p3d_ModelMatrix * pos;
    vec3 wn = normalize(mat3(p3d_ModelMatrix) * nrm);
#ifdef WIND
    wp.xyz += wind_offset(wp.xyz, p3d_Color.a * WIND_SCALE);
#endif
#ifdef GRASS
    float gd = distance(wp.xy, u_cam_pos.xy);
    float shrink = smoothstep(u_grass.x, u_grass.y, gd);
    for (int i = 0; i < 4; i++) {
        shrink = max(shrink, 1.0 - smoothstep(u_bare[i].z * 0.72, u_bare[i].z, distance(wp.xy, u_bare[i].xy)));
    }
    wp.z -= shrink * p3d_Color.a * u_grass.z;
#endif
    v_wpos = wp.xyz;
    v_normal = wn;
    v_color = p3d_Color;
    v_uv = p3d_MultiTexCoord0;
    gl_Position = p3d_ViewProjectionMatrix * wp;
}
"""

MAIN_FS = """
uniform sampler2D p3d_Texture0;
#ifdef GRASS
uniform vec4 u_grass;
#endif
#ifdef SKINNED
uniform vec4 u_wound[4];       // blood on the body: xyz a wound, in the body as it was built; w how wide (0: none)
in vec3 v_bind;
#endif
in vec3 v_wpos;
in vec3 v_normal;
in vec4 v_color;
in vec2 v_uv;
out vec4 frag_color;

void main() {
    if (dot(vec4(v_wpos, 1.0), u_clip) < 0.0) discard;
    vec4 tex = texture(p3d_Texture0, v_uv);
    float alpha = 1.0;
#ifdef ALPHA_TEST
    float dist = distance(v_wpos, u_cam_pos);
    // cards seen edge-on would smear into solid sheets: let them fade away instead
    vec3 face = normalize(cross(dFdx(v_wpos), dFdy(v_wpos)));
    vec3 vdir = (v_wpos - u_cam_pos) / max(dist, 0.001);
    float facing = abs(dot(face, vdir));
#ifdef GRASS
    // Seen from above, the dense foot of a grass card would show as a flat green sheet. So the
    // steeper the eye looks down on it, the more of the foot is left out: what stays are the
    // tips of the blades, which is what grass looks like from above. Nothing disappears.
    float steep = smoothstep(0.42, 0.88, abs(vdir.z));
    float above = v_color.a * u_grass.z;                // metres above the foot of the card
    // (a card seen from straight above is seen edge-on; under the eyes it is kept all the same)
    tex.a *= mix(smoothstep(0.22, 0.52, facing), 1.0, steep) * mix(1.0, smoothstep(0.04, 0.20, above), steep);
    // the foot of the card thins out, so the tuft grows out of the ground instead of standing on it
    // with a straight lower edge
    tex.a *= smoothstep(0.02, 0.16, above);
#else
    tex.a *= smoothstep(0.05, 0.26, facing);
#endif
    float cutoff = mix(0.5, 0.22, clamp(dist / 70.0, 0.0, 1.0));
    // (the edge is spread over about two pixels: with alpha to coverage that softens the outline of
    // each blade and leaf instead of cutting it out hard)
    alpha = (tex.a - cutoff) / max(fwidth(tex.a) * 2.0, 0.0001) + 0.5;
    if (alpha <= 0.0) discard;
    alpha = min(alpha, 1.0);
#endif
#ifdef GRASS
    tex.rgb *= 0.80 + 0.40 * texture(u_noise_tex, v_wpos.xy * 0.0071).b;
#endif
    vec3 albedo = pow(tex.rgb * v_color.rgb, vec3(2.2));
#ifdef GRASS
    {
        // the foot of a tuft lies in its own shade; the meadow goes in patches, lush and deep green in
        // one place, drier with straw-coloured tips in the next, and the tips catch more of the light
        float up = v_color.a * u_grass.z;                           // metres above the foot
        float green = clamp((albedo.g - albedo.r) / max(albedo.g, 0.001) * 3.0, 0.0, 1.0);
        float lush = texture(u_noise_tex, v_wpos.xy * 0.013 + vec2(0.31, 0.77)).g;
        float dry = smoothstep(0.50, 0.72, lush) * green;
        float tip = smoothstep(0.08, 0.45, up);
        albedo *= mix(0.72, 1.0, smoothstep(0.0, 0.22, up));
        albedo *= mix(vec3(1.0), vec3(0.80, 0.98, 0.78), smoothstep(0.45, 0.20, lush) * green);
        albedo = mix(albedo, albedo * vec3(1.55, 1.18, 0.52), dry * (0.35 + 0.55 * tip));
        albedo *= 1.0 + 0.18 * tip * green;
    }
#endif
#ifdef FOLIAGE
    {
        // no two crowns quite the same green: some deeper and cooler, some yellower in the sun, and
        // within one crown the leaves go lighter and darker in clumps
        float t = texture(u_noise_tex, v_wpos.xy * 0.031 + vec2(0.13, 0.57)).r;
        float clump = texture(u_noise_tex, v_wpos.xy * 0.21 + v_wpos.zz * 0.17).b;
        albedo *= mix(vec3(0.80, 0.90, 0.86), vec3(1.16, 1.08, 0.78), smoothstep(0.25, 0.75, t));
        albedo *= 0.84 + 0.32 * clump;
    }
#endif
#ifdef TRUNK
    {
        // where the trunk stands in the ground it is darker, damp, and moss grows up one side of it
        // and on the upper sides of the boughs (not on the white birch)
        float foot = 1.0 - smoothstep(0.0, 0.006, v_color.a);
        vec3 nn = normalize(v_normal);
        float side = smoothstep(-0.1, 0.7, nn.y * 0.8 + nn.z * 0.6);
        float pale = smoothstep(0.35, 0.55, dot(tex.rgb, vec3(0.333)));
        float m = texture(u_noise_tex, v_wpos.xy * 0.9 + v_wpos.zz * 0.45).g;
        float moss = smoothstep(0.42, 0.70, m) * side * (0.35 + 0.65 * foot) * (1.0 - pale);
        albedo *= mix(1.0, 0.62, foot);
        albedo = mix(albedo, vec3(0.045, 0.075, 0.018), moss * 0.75);
        // the furrows of the bark wash out in the distance: give back a little of their depth
        albedo *= 0.80 + 0.40 * smoothstep(0.05, 0.45, dot(tex.rgb, vec3(0.333)));
    }
#endif
#ifdef SKINNED
    if (v_color.a < 0.97) {
        // a person drawn in detail (figure.py): the alpha of the colour says what this is made of, and
        // each stuff gets a fine pattern of its own, laid on the body as it was built (it moves with it)
        int m = int(v_color.a * 10.0 + 0.5);
        vec3 b = v_bind;
        float k = 1.0;
        if (m == 9) {               // cloth: a fine weave (it fades out before it could shimmer), a little uneven
            float ph = (b.x + b.y) * 1400.0;
            float pv = b.z * 1400.0;
            float fade = 1.0 - clamp(max(fwidth(ph), fwidth(pv)) * 0.35, 0.0, 1.0);
            k = 0.95 + 0.07 * sin(ph) * sin(pv) * fade
                + 0.12 * (texture(u_noise_tex, b.xz * 3.1 + b.yy * 2.3).r - 0.5);
        } else if (m == 8) {        // leather: grain, and where it is worn paler
            float g = texture(u_noise_tex, b.xz * 19.0 + b.yy * 13.0).g;
            float w = texture(u_noise_tex, b.xz * 2.3 + b.yy * 1.7 + 0.5).b;
            k = 0.88 + 0.16 * g + 0.20 * (w - 0.5);
        } else if (m == 7) {        // hair: streaks along it
            float st = texture(u_noise_tex, vec2((b.x + b.y * 0.7) * 26.0, b.z * 1.2)).r;
            k = 0.76 + 0.44 * st;
        } else if (m == 6) {        // iron and brass
            k = 0.90 + 0.20 * texture(u_noise_tex, b.xz * 11.0 + b.yy * 7.0).r;
        } else if (m == 5) {        // skin: without the grain that cloth and leather have (it showed as pores
                                    // close up), faintly uneven in soft patches instead
            albedo = pow(v_color.rgb * 0.92, vec3(2.2));            // (0.92: what the grain is on the whole)
            k = 0.985 + 0.03 * (texture(u_noise_tex, b.xz * 1.6 + b.yy * 1.1).g - 0.5);
        } else if (m == 4) {        // wool: coarse
            k = 0.82 + 0.34 * texture(u_noise_tex, b.xz * 13.0 + b.yy * 9.0).r;
        }
        albedo *= k;
    }
    if (u_wound[0].w > 0.0) {
        // a wound: a blot with a ragged rim, and what has run down from it
        float rag = texture(u_noise_tex, v_bind.xz * 1.7 + v_bind.yy * 1.3).r;
        float rag2 = texture(u_noise_tex, v_bind.xy * 2.9 + 0.37).r;
        float blood = 0.0;
        for (int i = 0; i < 4; i++) {
            float r = u_wound[i].w;
            if (r <= 0.0) continue;
            vec3 q = (v_bind - u_wound[i].xyz) / r;
            float blot = 1.0 - smoothstep(0.50, 1.0, length(q) * (0.70 + 0.60 * rag));
            float run = (1.0 - smoothstep(0.14, 0.36, length(q.xy) * (0.6 + 0.8 * rag2)))
                      * step(q.z, 0.0) * (1.0 - smoothstep(1.2, 2.4 + 2.6 * rag, -q.z));
            blood = max(blood, max(blot, 0.85 * run));
        }
        albedo = mix(albedo, vec3(0.13, 0.004, 0.004), blood * 0.94);
    }
#endif
    vec3 n = normalize(v_normal);
#ifdef FLIP_BACK
    if (!gl_FrontFacing) n = -n;
#endif
    vec3 c = shade(albedo, n, v_wpos, WRAP, TRANSLUCENCY);
    c = apply_fog(c, v_wpos);
    frag_color = vec4(tonemap(c), alpha);
}
"""

TERRAIN_FS = """
uniform sampler2D u_splat;
uniform sampler2D u_tex_grass;
uniform sampler2D u_tex_dirt;
uniform sampler2D u_tex_rock;
uniform sampler2D u_tex_sand;
uniform vec4 u_splat_map;      // xy: 1 / (width, height) of the land, zw: what is added to a place first
in vec3 v_wpos;
in vec3 v_normal;
in vec4 v_color;               // red: 1 - ice, alpha: 1 - snow (what lies on the ground there)
in vec2 v_uv;
out vec4 frag_color;

void main() {
    if (dot(vec4(v_wpos, 1.0), u_clip) < 0.0) discard;
    vec4 sp = texture(u_splat, (v_wpos.xy + u_splat_map.zw) * u_splat_map.xy);
    float dist = distance(v_wpos, u_cam_pos);
    float far = smoothstep(10.0, 60.0, dist);
    vec2 uv = v_wpos.xy * 0.27;
    vec2 uv2 = v_wpos.xy * 0.063;
    vec3 g = mix(texture(u_tex_grass, uv).rgb, texture(u_tex_grass, uv2).rgb, far);
    vec3 d = mix(texture(u_tex_dirt, uv).rgb, texture(u_tex_dirt, uv2).rgb, far);
    vec3 r = mix(texture(u_tex_rock, uv * 0.6).rgb, texture(u_tex_rock, uv2 * 0.6).rgb, far);
    vec3 s = mix(texture(u_tex_sand, uv).rgb, texture(u_tex_sand, uv2).rgb, far);
    float wg = max(1.0 - sp.r - sp.g - sp.b, 0.0);
    vec3 alb = (g * wg + d * sp.r + r * sp.g + s * sp.b) / max(wg + sp.r + sp.g + sp.b, 0.001);
    vec4 nz = texture(u_noise_tex, v_wpos.xy * 0.0071);
    alb *= 0.80 + 0.40 * nz.b;
    alb *= 1.0 - 0.45 * sp.a;
    // the glacier's ice, blue in its cracks; and snow on the heights
    float ice = 1.0 - v_color.r;
    float snow = 1.0 - v_color.a;
    float grain = texture(u_noise_tex, v_wpos.xy * 0.043).g;
    float crack = texture(u_noise_tex, v_wpos.xy * 0.017 + 0.3).a;
    vec3 icec = mix(vec3(0.36, 0.60, 0.74), vec3(0.74, 0.86, 0.92), smoothstep(0.30, 0.62, crack));
    alb = mix(alb, icec, ice * 0.92);
    alb = mix(alb, vec3(0.90, 0.92, 0.96), smoothstep(0.30, 0.70, snow + (grain - 0.5) * 0.4));
    vec3 albedo = pow(alb, vec3(2.2));
    vec3 c = shade(albedo, normalize(v_normal), v_wpos, 0.0, 0.0);
    c = apply_fog(c, v_wpos);
    frag_color = vec4(tonemap(c), 1.0);
}
"""

# ---------------------------------------------------------------------------- shadow pass
DEPTH_VS = """
uniform mat4 p3d_ViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
#ifdef SKINNED
#ifdef SKIN4
uniform mat4 bones4[BONE4_COUNT];
in vec4 joints;
in vec4 weights;
#else
uniform mat4 bones[BONE_COUNT];
in vec4 skin;
#endif
#endif
out vec2 v_uv;

void main() {
    vec4 pos = p3d_Vertex;
#ifdef SKINNED
#ifdef SKIN4
    pos = (bones4[int(joints.x + 0.5)] * weights.x + bones4[int(joints.y + 0.5)] * weights.y
         + bones4[int(joints.z + 0.5)] * weights.z + bones4[int(joints.w + 0.5)] * weights.w) * pos;
#else
    int j0 = int(skin.x + 0.5);
    int j1 = int(skin.y + 0.5);
    pos = (bones[j0] * skin.z + bones[j1] * (1.0 - skin.z)) * pos;
#endif
#endif
    vec4 wp = p3d_ModelMatrix * pos;
#ifdef WIND
    wp.xyz += wind_offset(wp.xyz, p3d_Color.a * WIND_SCALE);
#endif
    v_uv = p3d_MultiTexCoord0;
    gl_Position = p3d_ViewProjectionMatrix * wp;
}
"""

DEPTH_FS = """
uniform sampler2D p3d_Texture0;
in vec2 v_uv;
out vec4 frag_color;

void main() {
#ifdef ALPHA_TEST
    // The sun sees the leaf cards small, so their alpha arrives blurred. A high cut keeps
    // the gaps between the leaves open; otherwise every card would cast a solid square.
    // (Reading a sharper texture level instead halves the frame rate at 4096.)
    if (texture(p3d_Texture0, v_uv).a < 0.62) discard;
#endif
    frag_color = vec4(1.0);
}
"""

# ---------------------------------------------------------------------------- sky
SKY_VS = """
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
out vec3 v_dir;

void main() {
    v_dir = p3d_Vertex.xyz;
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
}
"""

SKY_FS = """
in vec3 v_dir;
out vec4 frag_color;

float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}

void main() {
    vec3 d = normalize(v_dir);
    vec3 c = sky_base(d);
    // dawn and dusk: a warm band low on the sun's side
    vec2 toward = normalize(u_sunpos.xy + vec2(0.0001));
    float side = max(dot(normalize(d.xy + vec2(0.0001)), toward), 0.0);
    float low = exp(-max(d.z, 0.0) * 5.5);
    c += vec3(1.0, 0.40, 0.14) * u_skyfx.y * low * (0.18 + 0.82 * side * side) * 0.75;
    // stars
    if (u_skyfx.x > 0.01 && d.z > 0.0) {
        vec3 sp = d * 170.0;
        vec3 cell = floor(sp);
        float h = hash13(cell);
        if (h > 0.986) {
            float b = (h - 0.986) / 0.014;
            float r = length(fract(sp) - 0.5);
            float tw = 0.72 + 0.28 * sin(u_time * (1.5 + h * 31.0) + h * 600.0);
            c += vec3(0.82, 0.90, 1.0) * smoothstep(0.40, 0.04, r) * (0.10 + 0.85 * b * b) * tw
                 * u_skyfx.x * smoothstep(0.0, 0.14, d.z);
        }
    }
    // the sun and the moon themselves
    float sd = dot(d, u_sunpos.xyz);
    vec3 sun_c = mix(vec3(1.0, 0.45, 0.18), vec3(1.0, 0.94, 0.82), smoothstep(0.0, 0.30, u_sunpos.z));
    c += sun_c * smoothstep(0.99955, 0.99985, sd) * 26.0 * u_sunpos.w;
    c += sun_c * pow(max(sd, 0.0), 900.0) * 1.6 * u_sunpos.w;
    float md = dot(d, u_moonpos.xyz);
    float moon = smoothstep(0.99940, 0.99962, md) * u_moonpos.w;
    float mare = texture(u_noise_tex, d.xy * 9.0 + d.z * 5.0).g;
    c = mix(c, vec3(0.62, 0.68, 0.80) * (0.55 + 0.45 * mare) * (0.35 + 0.65 * u_skyfx.x), moon);
    c += vec3(0.35, 0.42, 0.60) * pow(max(md, 0.0), 500.0) * 0.10 * u_moonpos.w * u_skyfx.x;
    if (d.z < 0.0) {
        c = mix(c, u_fog.rgb, clamp(-d.z * 6.0, 0.0, 1.0));
    } else {
        float k = CLOUD_H / (d.z + 0.07);
        vec2 uv = (u_cam_pos.xy + d.xy * k) * u_cloud.z + u_cloud.xy;
        float n = cloud_density(uv);
        float cov = smoothstep(u_cloud.w, u_cloud.w + 0.16, n);
        vec2 sdir = normalize(u_sun_dir.xy + vec2(0.0001));
        float n2 = cloud_density(uv + sdir * 0.018);
        float lit = clamp(0.62 + (n - n2) * 5.0, 0.0, 1.0);
        float thick = smoothstep(u_cloud.w, u_cloud.w + 0.45, n);
        vec3 bright = u_sun_color * 0.36 + u_amb_sky * 0.9;
        vec3 dim = u_amb_sky * 0.95 + u_sun_color * 0.05;
        vec3 cc = mix(dim, bright, lit * (1.0 - 0.35 * thick));
        float fade = smoothstep(0.0, 0.16, d.z);
        cc = mix(u_sky_horizon, cc, fade * 0.8 + 0.2);
        c = mix(c, cc, cov * fade);
    }
    frag_color = vec4(tonemap(c), 1.0);
}
"""

# ---------------------------------------------------------------------------- water
WATER_VS = """
uniform mat4 p3d_ViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
out vec3 v_wpos;
out vec4 v_clip;

void main() {
    vec4 wp = p3d_ModelMatrix * p3d_Vertex;
    v_wpos = wp.xyz;
    v_clip = p3d_ViewProjectionMatrix * wp;
    gl_Position = v_clip;
}
"""

WATER_FS = """
uniform sampler2D u_water_normal;
uniform sampler2D u_depth_tex;     // r: depth 0 .. 1.5 m, g: depth 0 .. 8 m
uniform sampler2D u_refl_tex;
uniform vec4 u_refl;               // x: planar reflection on, y: distortion
uniform vec4 u_terrain;
in vec3 v_wpos;
in vec4 v_clip;
out vec4 frag_color;

void main() {
    vec2 uv = v_wpos.xy;
    float wdist = distance(v_wpos, u_cam_pos);
    vec3 n1 = texture(u_water_normal, uv * 0.052 + u_time * vec2(0.009, 0.005)).xyz * 2.0 - 1.0;
    vec3 n2 = texture(u_water_normal, uv * 0.019 + u_time * vec2(-0.004, 0.006)).xyz * 2.0 - 1.0;
    // close by, the fine ripples the wind raises on the waves (they fade out before they could shimmer)
    vec3 n3 = texture(u_water_normal, uv * 0.21 + u_time * vec2(0.021, -0.014)).xyz * 2.0 - 1.0;
    float near = 1.0 - smoothstep(4.0, 26.0, wdist);
    // gusts: darker patches of rougher water that drift across the lake, calmer stretches between them
    float gust = texture(u_noise_tex, uv * 0.0061 + u_time * vec2(0.0042, 0.0027)).b;
    gust = smoothstep(0.30, 0.78, gust);
    float wstr = mix(0.22, 0.10, clamp(wdist / 120.0, 0.0, 1.0)) * (0.55 + 0.85 * gust);
#ifdef SWAMP
    wstr *= 0.22;                       // (the swamp's water lies still)
#endif
    vec3 n = normalize(vec3((n1.xy + n2.xy) * wstr + n3.xy * 0.07 * near * (0.5 + gust), 1.0));
    vec3 v = normalize(u_cam_pos - v_wpos);
    bool under = u_cam_pos.z < u_water.x;
    if (under) n.z = -n.z;
    float ndv = max(dot(n, v), 0.0);
    float fres = 0.025 + 0.975 * pow(1.0 - ndv, 5.0);

    vec2 dd = texture(u_depth_tex, v_wpos.xy * u_terrain.x + 0.5).rg;
    float shallow = dd.r * 1.5;
    float depth = dd.g * 8.0;
    float sh = shadow_factor(v_wpos, vec3(0.0, 0.0, 1.0)) * cloud_shadow(v_wpos);
    vec3 light = u_sun_color * max(u_sun_dir.z, 0.0) * sh + u_amb_sky;
    vec3 body = mix(vec3(0.10, 0.26, 0.22), vec3(0.012, 0.055, 0.07), smoothstep(0.0, 3.2, depth)) * light * 0.5;
#ifdef SWAMP
    body = mix(vec3(0.075, 0.07, 0.035), vec3(0.025, 0.028, 0.015), smoothstep(0.0, 0.6, depth)) * light * 0.55;
#endif

    vec3 r = reflect(-v, n);
    r.z = abs(r.z);
    vec3 sky = sky_base(r);
    float k = CLOUD_H / (r.z + 0.07);
    vec2 cuv = (v_wpos.xy + r.xy * k) * u_cloud.z + u_cloud.xy;
    float cov = cloud_cover(cuv) * smoothstep(0.0, 0.16, r.z);
    sky = mix(sky, u_sun_color * 0.30 + u_amb_sky * 0.9, cov * 0.85);
    // the sun on the water: a soft sheen, and glints off the ripples (fewer close by, where they were salt)
    float rs = max(dot(r, u_sun_dir), 0.0);
    float spec = (pow(rs, 300.0) * 2.6 * (0.45 + 0.55 * smoothstep(3.0, 30.0, wdist)) + pow(rs, 40.0) * 0.10) * sh;
    if (u_refl.x <= 0.5) {
        // (no mirror image of the shore: low down, it is the dark of the trees and banks that the water
        // shows, not the sky)
        vec3 banks = vec3(0.07, 0.11, 0.06) * (u_sun_color * 0.5 * max(u_sun_dir.z, 0.0) + u_amb_sky * 0.8);
        sky = mix(banks, sky, smoothstep(0.02, 0.30, r.z));
    }

    vec3 body_c = tonemap(apply_fog(body, v_wpos));
    vec3 refl_c = tonemap(apply_fog(sky, v_wpos));
    float alpha;
    if (under) {
        // seen from below: bright, wobbly window to the sky
        refl_c = tonemap(mix(u_fog.rgb, sky, 0.6));
        frag_color = vec4(mix(refl_c, tonemap(u_fog.rgb), fres * 0.5), 0.75);
        return;
    }
    if (u_refl.x > 0.5) {
        vec2 suv = v_clip.xy / v_clip.w * 0.5 + 0.5;
        suv += n.xy * u_refl.y;
        vec4 rc = texture(u_refl_tex, clamp(suv, 0.002, 0.998));
        refl_c = rc.rgb;
    }
    vec3 col = mix(body_c, refl_c, fres) + u_sun_color * spec * 0.4;
    // in the shallows the sun, bent by the ripples, plays in bright lines over the bottom
    float c1 = texture(u_noise_tex, uv * 0.83 + n.xy * 0.35 + u_time * vec2(0.031, 0.018)).g;
    float c2 = texture(u_noise_tex, uv * 1.37 - n.xy * 0.25 + u_time * vec2(-0.022, 0.027)).r;
    float caus = smoothstep(0.62, 0.92, 1.0 - abs(c1 - c2) * 2.2) * (1.0 - smoothstep(0.15, 1.3, depth));
#ifdef SWAMP
    caus = 0.0;
#endif
    col += tonemap(u_sun_color * max(u_sun_dir.z, 0.0)) * caus * sh * 0.10 * (1.0 - fres);
    alpha = clamp(smoothstep(0.0, 0.45, shallow) * 0.5 + smoothstep(0.0, 2.2, depth) * 0.42 + fres, 0.0, 1.0);
    // a soft line of foam where the water meets the shore
    float fn = texture(u_noise_tex, uv * 0.11 + u_time * vec2(0.01, -0.007)).a;
    float foam = (1.0 - smoothstep(0.0, 0.16, shallow)) * smoothstep(0.35, 0.7, fn + 0.25 * sin(u_time * 0.8 + uv.x * 0.6));
    col = mix(col, vec3(0.9, 0.93, 0.92) * (0.55 + 0.45 * sh), foam * 0.55);
    alpha = max(alpha, foam * 0.6) * smoothstep(0.0, 0.03, shallow);
#ifdef SWAMP
    // black, still water, a scum of duckweed over much of it, thickest at the edges
    col = mix(body_c, refl_c, fres * 0.6) + u_sun_color * spec * 0.25;
    float dw = texture(u_noise_tex, uv * 0.11).g * 0.85 + texture(u_noise_tex, uv * 0.9).r * 0.15;
    dw = smoothstep(0.60, 0.68, dw + (1.0 - smoothstep(0.0, 0.30, shallow)) * 0.22);
    dw *= 0.55 + 0.45 * smoothstep(0.25, 0.6, texture(u_noise_tex, uv * 3.1).b);     // (specks of open water in it)
    vec3 weed = vec3(0.10, 0.15, 0.035) * (u_sun_color * max(u_sun_dir.z, 0.0) * sh + u_amb_sky) * (0.8 + 0.4 * texture(u_noise_tex, uv * 6.0).b);
    col = mix(col, tonemap(apply_fog(weed, v_wpos)), dw);
    alpha = clamp(smoothstep(0.0, 0.10, shallow) * 0.92 + fres * 0.3, 0.0, 1.0);
#endif
    frag_color = vec4(col, alpha);
}
"""

# ---------------------------------------------------------------------------- running water
STREAM_VS = """
uniform mat4 p3d_ViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec3 v_wpos;
out vec4 v_color;
out vec2 v_uv;

void main() {
    vec4 wp = p3d_ModelMatrix * p3d_Vertex;
    v_wpos = wp.xyz;
    v_color = p3d_Color;
    v_uv = p3d_MultiTexCoord0;
    gl_Position = p3d_ViewProjectionMatrix * wp;
}
"""

# colour: r foam, g how fast it runs, b 1 where it falls freely, a how much of it is there (the
# edges fade out). uv: x across the stream (0 .. 1), y metres along it.
STREAM_FS = """
uniform sampler2D u_water_normal;
in vec3 v_wpos;
in vec4 v_color;
in vec2 v_uv;
out vec4 frag_color;

void main() {
    // (uv.y counts the time the water takes to get there, at 0.8 m/s for each second: so where it runs
    // faster its ripples are drawn out, and they always run downstream. A speed of its own at each
    // vertex, times the clock, made them run back up the stream where it sped up, more so the longer
    // the game had run: river.py, FLOW_V)
    float run = 0.8 * u_time;
    vec3 n1 = texture(u_water_normal, vec2(v_uv.x * 0.85, v_uv.y * 0.21 - run * 0.21)).xyz * 2.0 - 1.0;
    vec3 n2 = texture(u_water_normal, vec2(v_uv.x * 1.9 + 0.31, v_uv.y * 0.47 - run * 0.52)).xyz * 2.0 - 1.0;
    vec3 n = normalize(vec3((n1.xy + n2.xy) * 0.30, 1.0));
    vec3 v = normalize(u_cam_pos - v_wpos);
    float ndv = max(dot(n, v), 0.0);
    float fres = 0.03 + 0.97 * pow(1.0 - ndv, 5.0);
    float under = cave_light(v_wpos);          // in a tunnel no sky shines on the water
    float sh = shadow_factor(v_wpos, vec3(0.0, 0.0, 1.0)) * cloud_shadow(v_wpos) * under;
    vec3 light = u_sun_color * max(u_sun_dir.z, 0.0) * sh + u_amb_sky * under;
    // clear water: greenish at the edges where the bed shows through it, deeper and darker toward the
    // middle of the course, where it is deep (see the alpha below)
    float mid = 1.0 - pow(abs(v_uv.x - 0.5) * 2.0, 2.0);
    vec3 body = mix(vec3(0.13, 0.25, 0.17), vec3(0.025, 0.085, 0.085), mid) * light * 0.5;
    vec3 r = reflect(-v, n);
    r.z = abs(r.z);
    vec3 sky = sky_base(r) * under * under;
    // low down it mirrors the banks and the trees along them, not the sky: that made it milky white
    vec3 banks = vec3(0.07, 0.11, 0.05) * light * 0.9;
    sky = mix(banks, sky, smoothstep(0.03, 0.38, r.z));
    float wdist = distance(v_wpos, u_cam_pos);
    float spec = pow(max(dot(r, u_sun_dir), 0.0), 240.0) * 3.0 * sh * (0.35 + 0.65 * smoothstep(3.0, 25.0, wdist));
    vec3 col = mix(tonemap(apply_fog(body, v_wpos)), tonemap(apply_fog(sky, v_wpos)), fres) + u_sun_color * spec * 0.4;
    // the sun playing over the stones of the bed, in lines that run with the water
    float c1 = texture(u_noise_tex, vec2(v_uv.x * 0.9, v_uv.y * 0.6 - run * 0.5) + n.xy * 0.3).g;
    float c2 = texture(u_noise_tex, vec2(v_uv.x * 1.6 + 0.2, v_uv.y * 0.9 - run * 0.8) - n.xy * 0.2).r;
    float caus = smoothstep(0.62, 0.92, 1.0 - abs(c1 - c2) * 2.2);
    col += tonemap(u_sun_color * max(u_sun_dir.z, 0.0)) * caus * sh * 0.07 * (1.0 - fres);
    // foam: white streaks that run with the water, thick where it falls, a thin line along the banks
    float f1 = texture(u_noise_tex, vec2(v_uv.x * 0.37, v_uv.y * 0.09 - run * 0.11)).a;
    float f2 = texture(u_noise_tex, vec2(v_uv.x * 1.1 + 0.5, v_uv.y * 0.27 - run * 0.36)).r;
    float edge = smoothstep(0.26, 0.48, abs(v_uv.x - 0.5)) * 0.22;
    float amount = clamp(v_color.r * 1.25 + edge, 0.0, 1.0);
    float foam = amount * smoothstep(0.82 - amount * 0.75, 1.02 - amount * 0.55, f1 * 0.6 + f2 * 0.6);
    vec3 white = tonemap(apply_fog(vec3(0.80, 0.84, 0.86) * light * 0.62, v_wpos));
    col = mix(col, white, foam);
    float alpha = clamp(0.30 + 0.38 * mid + fres * 0.55 + foam * 0.6, 0.0, 1.0) * v_color.a;
    if (v_color.b > 0.5) {
        // falling water: long white threads with darker gaps between them, thinner towards the edges
        float s1 = texture(u_noise_tex, vec2(v_uv.x * 2.1, v_uv.y * 0.035 - run * 0.045)).g;
        float s2 = texture(u_noise_tex, vec2(v_uv.x * 5.3 + 0.4, v_uv.y * 0.09 - run * 0.12)).r;
        float thread = smoothstep(0.30, 0.72, s1 * 0.62 + s2 * 0.48);
        vec3 deep = tonemap(apply_fog(vec3(0.30, 0.42, 0.44) * light * 0.5, v_wpos));
        col = mix(deep, white, 0.35 + 0.65 * thread);
        alpha = (0.50 + 0.50 * thread) * v_color.a;
    }
    frag_color = vec4(col, alpha);
}
"""

# ---------------------------------------------------------------------------- particles / fire
SPRITE_VS = """
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec3 v_wpos;
out vec4 v_color;
out vec2 v_uv;

void main() {
    v_wpos = (p3d_ModelMatrix * p3d_Vertex).xyz;
    v_color = p3d_Color;
    v_uv = p3d_MultiTexCoord0;
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
}
"""

SPRITE_FS = """
uniform sampler2D p3d_Texture0;
in vec3 v_wpos;
in vec4 v_color;
in vec2 v_uv;
out vec4 frag_color;

void main() {
    vec4 tex = texture(p3d_Texture0, v_uv);
    vec3 albedo = pow(tex.rgb * v_color.rgb, vec3(2.2));
#ifdef EMISSIVE
    vec3 c = albedo * 3.0;
#else
    float sh = shadow_factor(v_wpos, vec3(0.0, 0.0, 1.0));
    vec3 c = albedo * (u_sun_color * 0.45 * sh + u_amb_sky * 1.1);
    c = apply_fog(c, v_wpos);
#endif
    frag_color = vec4(tonemap(c), tex.a * v_color.a);
}
"""

FLAME_FS = """
in vec3 v_wpos;
in vec4 v_color;
in vec2 v_uv;
out vec4 frag_color;

void main() {
    float seed = v_color.r * 7.0;
    float n1 = texture(u_noise_tex, vec2(v_uv.x * 0.35 + seed, v_uv.y * 0.30 - u_time * 0.55)).g;
    float n2 = texture(u_noise_tex, vec2(v_uv.x * 0.9 - seed, v_uv.y * 0.75 - u_time * 1.15)).r;
    float x = abs(v_uv.x - 0.5) * 2.0;
    float body = (1.0 - v_uv.y) - x * (0.75 + 0.9 * v_uv.y);
    float f = clamp(body * 1.5 + (n1 + n2 - 1.0) * 1.1, 0.0, 1.0);
    f = smoothstep(0.18, 0.8, f) * smoothstep(0.0, 0.16, v_uv.y) * (1.0 - smoothstep(0.55, 0.95, x));
    vec3 c = mix(vec3(1.0, 0.22, 0.02), vec3(1.0, 0.86, 0.42), smoothstep(0.2, 0.9, f)) * f * v_color.a;
    frag_color = vec4(pow(c, vec3(0.8)), f);
}
"""

# ---------------------------------------------------------------------------- 2D item icons
ICON_VS = """
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat3 p3d_NormalMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec3 v_normal;
out vec4 v_color;
out vec2 v_uv;

void main() {
    v_normal = p3d_NormalMatrix * p3d_Normal;
    v_color = p3d_Color;
    v_uv = p3d_MultiTexCoord0;
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
}
"""

ICON_FS = """
uniform sampler2D p3d_Texture0;
in vec3 v_normal;
in vec4 v_color;
in vec2 v_uv;
out vec4 frag_color;

void main() {
    vec4 tex = texture(p3d_Texture0, v_uv);
#ifdef ALPHA_TEST
    if (tex.a < 0.4) discard;
#endif
    vec3 n = normalize(v_normal);
    vec3 l = normalize(vec3(-0.45, 0.65, 0.62));
    float d = max(dot(n, l), 0.0) * 0.75 + max(dot(n, vec3(0.6, -0.2, 0.3)), 0.0) * 0.18;
    vec3 c = tex.rgb * v_color.rgb * (0.42 + d);
    frag_color = vec4(c, 1.0);
}
"""


def _build(vs_body, fs_body, defines=(), vs_extra="", fs_extra=""):
    defs = "".join("#define %s\n" % d for d in defines)
    vs = HEADER + defs + UNIFORMS + vs_extra + vs_body
    fs = HEADER + defs + UNIFORMS + fs_extra + fs_body
    shader = Shader.make(Shader.SL_GLSL, vs, fs)
    return shader


class ShaderLib:
    """Builds and caches the shader variants."""

    def __init__(self):
        self._cache = {}

    def get(self, name):
        if name in self._cache:
            return self._cache[name]
        shader = self._make(name)
        self._cache[name] = shader
        return shader

    def _make(self, name):
        opaque = ["WRAP 0.0", "TRANSLUCENCY 0.0"]
        if name == "object":
            return _build(MAIN_VS, MAIN_FS, opaque, fs_extra=LIGHTING)
        if name == "object_cutout":
            return _build(MAIN_VS, MAIN_FS, opaque + ["ALPHA_TEST", "FLIP_BACK"], fs_extra=LIGHTING)
        if name == "skinned":
            return _build(MAIN_VS, MAIN_FS, opaque + ["SKINNED"], fs_extra=LIGHTING)
        if name == "skinned4":
            return _build(MAIN_VS, MAIN_FS, opaque + ["SKINNED", "SKIN4"], fs_extra=LIGHTING)
        if name == "trunk":
            return _build(MAIN_VS, MAIN_FS, opaque + ["WIND", "WIND_SCALE 1.0", "TRUNK"], WIND, LIGHTING)
        if name == "foliage":
            return _build(MAIN_VS, MAIN_FS,
                          ["WRAP 0.45", "TRANSLUCENCY 0.45", "ALPHA_TEST", "WIND", "WIND_SCALE 1.0", "FOLIAGE"],
                          WIND, LIGHTING)
        if name == "grass":
            return _build(MAIN_VS, MAIN_FS,
                          ["WRAP 0.3", "TRANSLUCENCY 0.22", "ALPHA_TEST", "WIND", "WIND_SCALE 0.22", "GRASS"],
                          WIND, LIGHTING)
        if name == "terrain":
            return _build(MAIN_VS, TERRAIN_FS, [], fs_extra=LIGHTING)
        if name == "water":
            return _build(WATER_VS, WATER_FS, [], fs_extra=LIGHTING)
        if name == "swamp_water":
            return _build(WATER_VS, WATER_FS, ["SWAMP"], fs_extra=LIGHTING)
        if name == "stream":
            return _build(STREAM_VS, STREAM_FS, [], fs_extra=LIGHTING)
        if name == "sky":
            return _build(SKY_VS, SKY_FS, [], fs_extra=LIGHTING)
        if name == "sprite":
            return _build(SPRITE_VS, SPRITE_FS, [], fs_extra=LIGHTING)
        if name == "sprite_glow":
            return _build(SPRITE_VS, SPRITE_FS, ["EMISSIVE"], fs_extra=LIGHTING)
        if name == "flame":
            return _build(SPRITE_VS, FLAME_FS, [], fs_extra=LIGHTING)
        if name == "depth":
            return _build(DEPTH_VS, DEPTH_FS, [])
        if name == "depth_skinned":
            return _build(DEPTH_VS, DEPTH_FS, ["SKINNED"])
        if name == "depth_skinned4":
            return _build(DEPTH_VS, DEPTH_FS, ["SKINNED", "SKIN4"])
        if name == "depth_foliage":
            return _build(DEPTH_VS, DEPTH_FS, ["ALPHA_TEST", "WIND", "WIND_SCALE 1.0"], WIND)
        if name == "depth_trunk":
            return _build(DEPTH_VS, DEPTH_FS, ["WIND", "WIND_SCALE 1.0"], WIND)
        if name == "icon":
            return Shader.make(Shader.SL_GLSL, "#version 330\n" + ICON_VS, "#version 330\n" + ICON_FS)
        if name == "icon_cutout":
            return Shader.make(Shader.SL_GLSL, "#version 330\n" + ICON_VS,
                               "#version 330\n#define ALPHA_TEST\n" + ICON_FS)
        raise KeyError(name)
