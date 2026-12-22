"""The covered car: a low two-seat long-hood roadster in winter storage under a pale fabric dust cover.

The cover is a real cloth simulation: a flat sheet dropped onto a code-built collision body. The settled
sheet is cached in cache/built/ keyed by a hash of the shape and cloth numbers, so a warm build only loads it.

Car frame (before placement): origin on the floor at the middle of the body, nose toward -Y, +X right.
It is then rotated SPEC["place"]["rz"] degrees about Z and moved to (x, y).

    Bake / check on its own:  Blender -b --factory-startup -P tools/garage/props/car.py -- [--rebake]
    In the preview:           --car-stage body   shows the bare collision body (with --clay) instead of the cover
"""
import hashlib
import json
import math
import os
import sys
import time

GARAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if GARAGE not in sys.path:
    sys.path.insert(0, GARAGE)

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import kit  # noqa: E402
import plan  # noqa: E402

R = math.radians

SPEC = {
    "place": dict(x=plan.CAR["x"], y=plan.CAR["y"], rz=plan.CAR["rz"]),
    # Body loft, nose to tail: (y, half width, underside z, shoulder z, top-edge z, centreline crown z).
    # About 4.1 m long, 1.78 m wide, long hood, short tail.
    "body": dict(
        stations=[
            (-2.05, 0.50, 0.34, 0.46, 0.55, 0.57),
            (-1.98, 0.74, 0.22, 0.50, 0.62, 0.65),
            (-1.75, 0.86, 0.16, 0.58, 0.72, 0.73),
            (-1.22, 0.89, 0.15, 0.64, 0.80, 0.80),
            (-0.70, 0.88, 0.15, 0.66, 0.85, 0.86),
            (-0.20, 0.88, 0.15, 0.68, 0.89, 0.90),
            (0.15, 0.88, 0.15, 0.69, 0.91, 0.92),
            (0.70, 0.87, 0.15, 0.70, 0.92, 0.92),
            (1.28, 0.89, 0.17, 0.70, 0.94, 0.95),
            (1.70, 0.87, 0.22, 0.69, 0.93, 0.94),
            (1.97, 0.77, 0.30, 0.66, 0.88, 0.89),
            (2.05, 0.58, 0.40, 0.62, 0.84, 0.85),
        ],
        subsurf=2,
    ),
    # Soft top and windshield, cowl to behind the seats: (y, base half width, top half width, top z).
    "cabin": dict(
        base_z=0.84,
        stations=[
            (-0.05, 0.72, 0.68, 0.90),
            (0.08, 0.73, 0.65, 0.99),
            (0.28, 0.73, 0.61, 1.12),
            (0.48, 0.73, 0.58, 1.25),
            (0.72, 0.73, 0.57, 1.275),
            (0.98, 0.73, 0.57, 1.24),
            (1.20, 0.72, 0.57, 1.12),
            (1.38, 0.70, 0.55, 0.99),
            (1.50, 0.66, 0.52, 0.91),
        ],
        subsurf=2,
    ),
    "mirror": dict(x=0.96, y=0.10, z=0.96, r=0.085, scale=(1.15, 0.7, 0.62)),
    "wheel": dict(axle_f=-1.22, axle_r=1.28, track=1.53, radius=0.32, width=0.23, rim_r=0.215, squash=0.008,
                  segments=56),
    # Sheet: long side along Y, centred over the car, flat drop from above the roof.
    "cloth": dict(
        size=(3.5, 5.5), quad=0.035, taper=1.0, y_offset=-0.03, drop=0.25, frames=110,
        quality=8, mass=0.3, air=1.0, tension=15.0, compression=12.0, shear=10.0, bending=1.0,
        damping=5.0, bending_damping=0.5, collision_quality=4, distance=0.012, friction=8.0,
        self_collision=True, self_distance=0.008, self_friction=5.0,
        hem_rows=4, hem_shrink=0.28,
    ),
    "cover_post": dict(subdivide=1, tris=40000, smooth=0.15),
    "look": dict(cover="#a8a499", cover_rough=0.92, weave_scale=260.0, weave_bump=0.08, wrinkle_bump=0.15,
                 hem_dark="#8f8a80", dust=0.45,
                 tyre="#141414", rim="#2a2b2e", under="#0c0c0c"),
}

BUILT = os.path.join(kit.CACHE, "built")
TAGS = dict(group="car", hotspot="about")


def spec_hash():
    sim = {k: v for k, v in SPEC.items() if k not in ("place", "look")}
    return hashlib.sha1(json.dumps(sim, sort_keys=True).encode()).hexdigest()[:12]


def cache_path():
    return os.path.join(BUILT, f"car_cover_{spec_hash()}.npz")


def place_matrix():
    p = SPEC["place"]
    return Matrix.Translation((p["x"], p["y"], 0)) @ Matrix.Rotation(R(p["rz"]), 4, "Z")


# --------------------------------------------------------------------------- collision body

def _mesh_obj(name, bm, col=None):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    return ob


def _loft(bm, sections):
    """Ring-to-ring loft with capped ends. sections: list of [(x, y, z), ...] of equal length."""
    rings = [[bm.verts.new(p) for p in s] for s in sections]
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def _body_section(y, w, zb, zs, zt, zc):
    half = [(0.0, zb), (0.60 * w, zb), (0.94 * w, zb + 0.05), (w, (zb + zs) / 2), (w, zs),
            (0.95 * w, zt - 0.045), (0.80 * w, zt), (0.40 * w, zc - 0.012), (0.0, zc)]
    pts = half + [(-x, z) for x, z in reversed(half[1:-1])]
    return [(x, y, z) for x, z in pts]


def _cabin_section(y, wb, wt, top, zb):
    half = [(0.0, zb), (wb, zb), (wb, zb + 0.4 * (top - zb)), (wt + 0.05, top - 0.09), (wt, top - 0.035),
            (0.55 * wt, top - 0.008), (0.0, top)]
    pts = half + [(-x, z) for x, z in reversed(half[1:-1])]
    return [(x, y, z) for x, z in pts]


def _subdivide(ob, levels):
    mod = ob.modifiers.new("sub", "SUBSURF")
    mod.levels = mod.render_levels = levels
    kit.lib.apply_modifiers(ob)
    return ob


def body_shell(col=None, levels=None):
    b = SPEC["body"]
    bm = bmesh.new()
    _loft(bm, [_body_section(*s) for s in b["stations"]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _subdivide(_mesh_obj("car_body_shell", bm, col), b["subsurf"] if levels is None else levels)


def cabin_shell(col=None):
    c = SPEC["cabin"]
    bm = bmesh.new()
    _loft(bm, [_cabin_section(y, wb, wt, top, c["base_z"]) for y, wb, wt, top in c["stations"]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _subdivide(_mesh_obj("car_cabin_shell", bm, col), c["subsurf"])


def mirrors(col=None):
    m = SPEC["mirror"]
    out = []
    for side in (-1, 1):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=m["r"])
        bmesh.ops.scale(bm, vec=m["scale"], verts=bm.verts)
        bmesh.ops.translate(bm, vec=(side * m["x"], m["y"], m["z"]), verts=bm.verts)
        out.append(_mesh_obj("car_mirror", bm, col))
    return out


def wheel_centres():
    w = SPEC["wheel"]
    zc = w["radius"] - w["squash"]
    return [(sx * w["track"] / 2, y, zc) for y in (w["axle_f"], w["axle_r"]) for sx in (-1, 1)]


def wheel_colliders(col=None):
    w = SPEC["wheel"]
    out = []
    for c in wheel_centres():
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=w["radius"], radius2=w["radius"],
                              depth=w["width"])
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(R(90), 3, "Y"), verts=bm.verts)
        bmesh.ops.translate(bm, vec=c, verts=bm.verts)
        out.append(_mesh_obj("car_wheel_collider", bm, col))
    return out


def collision_body(col=None):
    return [body_shell(col), cabin_shell(col), *mirrors(col), *wheel_colliders(col)]


# --------------------------------------------------------------------------- cloth simulation

def _sheet(col):
    c = SPEC["cloth"]
    sx, sy = c["size"]
    nx, ny = round(sx / c["quad"]), round(sy / c["quad"])
    top = max(s[3] for s in SPEC["cabin"]["stations"])
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # taper < 1 narrows the front half of the sheet (the hood needs less cloth than the cabin).
    def half_w(j):
        t = min(1.0, 2.0 * j / ny)
        return sx / 2 * (c["taper"] + (1 - c["taper"]) * t)

    grid = [[bm.verts.new((half_w(j) * (2 * i / nx - 1), c["y_offset"] - sy / 2 + sy * j / ny, top + c["drop"]))
             for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for loop in f.loops:
                loop[uv].uv = (loop.vert.co.x + sx / 2, loop.vert.co.y - c["y_offset"] + sy / 2)  # metres
    ob = _mesh_obj("car_cover_sim", bm, col)
    # Hem band: the outer rows, for the optional elastic pull-in.
    vg = ob.vertex_groups.new(name="hem")
    rows = c["hem_rows"]
    for j in range(ny + 1):
        for i in range(nx + 1):
            d = min(i, j, nx - i, ny - j)
            if d < rows:
                vg.add([j * (nx + 1) + i], 1.0 - d / rows, "REPLACE")
    return ob


def simulate():
    """Drop the sheet on the body in a scratch scene; return (verts, tris, loop_uvs) in the car frame."""
    c = SPEC["cloth"]
    t0 = time.time()
    scene = bpy.data.scenes.new("car_sim")
    col = scene.collection
    colliders = collision_body(col)
    for o in colliders[:2]:
        lo, hi = kit.lib.bounds(o)
        print(f"[car] {o.name}: x {lo.x:.3f}..{hi.x:.3f}  y {lo.y:.3f}..{hi.y:.3f}  z {lo.z:.3f}..{hi.z:.3f}")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6.0)
    colliders.append(_mesh_obj("car_floor_collider", bm, col))
    for ob in colliders:
        ob.modifiers.new("collision", "COLLISION")
        ob.collision.cloth_friction = c["friction"]
        ob.collision.thickness_outer = 0.01
        ob.collision.damping = 0.6

    sheet = _sheet(col)
    mod = sheet.modifiers.new("cloth", "CLOTH")
    s = mod.settings
    s.quality = c["quality"]
    s.mass = c["mass"]
    s.air_damping = c["air"]
    s.tension_stiffness = c["tension"]
    s.compression_stiffness = c["compression"]
    s.shear_stiffness = c["shear"]
    s.bending_stiffness = c["bending"]
    s.tension_damping = s.compression_damping = s.shear_damping = c["damping"]
    s.bending_damping = c["bending_damping"]
    if c["hem_shrink"]:
        s.vertex_group_shrink = "hem"
        s.shrink_min = 0.0
        s.shrink_max = c["hem_shrink"]
    cs = mod.collision_settings
    cs.collision_quality = c["collision_quality"]
    cs.distance_min = c["distance"]
    cs.use_self_collision = c["self_collision"]
    cs.self_distance_min = c["self_distance"]
    cs.self_friction = c["self_friction"]
    mod.point_cache.frame_start = 1
    mod.point_cache.frame_end = c["frames"]
    scene.frame_start, scene.frame_end = 1, c["frames"]

    layer = scene.view_layers[0]
    for f in range(1, c["frames"] + 1):
        scene.frame_set(f)
        if f % 10 == 0:
            print(f"[car] cloth frame {f}/{c['frames']}  {time.time() - t0:.0f}s", flush=True)
    dg = layer.depsgraph
    me = bpy.data.meshes.new_from_object(sheet.evaluated_get(dg))
    sim_s = time.time() - t0

    # Post: one subdivision for smooth folds, a light smooth to take out solver jitter, decimate to budget.
    p = SPEC["cover_post"]
    ob = bpy.data.objects.new("car_cover_post", me)
    col.objects.link(ob)
    if p["smooth"]:
        sm = ob.modifiers.new("smooth", "SMOOTH")
        sm.factor, sm.iterations = p["smooth"], 1
    if p["subdivide"]:
        sub = ob.modifiers.new("sub", "SUBSURF")
        sub.levels = sub.render_levels = p["subdivide"]
        sub.boundary_smooth = "PRESERVE_CORNERS"
    n_tris = len(me.polygons) * 2 * 4 ** p["subdivide"]
    if n_tris > p["tris"]:
        dec = ob.modifiers.new("dec", "DECIMATE")
        dec.ratio = p["tris"] / n_tris
    ob.modifiers.new("tri", "TRIANGULATE")
    scene.frame_set(c["frames"])
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(layer.depsgraph))
    verts = np.empty(len(out.vertices) * 3, np.float32)
    out.vertices.foreach_get("co", verts)
    tris = np.empty(len(out.polygons) * 3, np.int32)
    out.polygons.foreach_get("vertices", tris)
    uvs = np.empty(len(out.loops) * 2, np.float32)
    out.uv_layers[0].data.foreach_get("uv", uvs)

    for o in list(col.objects):
        data = o.data
        bpy.data.objects.remove(o)
        if data and data.users == 0:
            bpy.data.meshes.remove(data)
    bpy.data.meshes.remove(out)
    bpy.data.scenes.remove(scene)
    print(f"[car] cloth sim {sim_s:.0f}s, total with post {time.time() - t0:.0f}s")
    return verts.reshape(-1, 3), tris.reshape(-1, 3), uvs.reshape(-1, 3, 2)


def cover_arrays(rebake=False):
    path = cache_path()
    if os.path.exists(path) and not rebake:
        d = np.load(path)
        if str(d["key"]) == spec_hash():
            return d["verts"], d["tris"], d["uvs"]
    v, t, uv = simulate()
    os.makedirs(BUILT, exist_ok=True)
    np.savez_compressed(path, key=spec_hash(), verts=v, tris=t, uvs=uv)
    print(f"[car] cached cover -> {path}")
    return v, t, uv


def hem_stats(v, t):
    """Heights of the open border of the cover, by side of the car (car frame)."""
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    uniq, count = np.unique(e, axis=0, return_counts=True)
    ids = np.unique(uniq[count == 1])
    p = v[ids]
    out = {}
    for name, mask in (("left", (p[:, 0] < -0.5) & (np.abs(p[:, 1]) < 1.4)),
                       ("right", (p[:, 0] > 0.5) & (np.abs(p[:, 1]) < 1.4)),
                       ("front", (p[:, 1] < -1.8) & (np.abs(p[:, 0]) < 0.6)),
                       ("rear", (p[:, 1] > 1.8) & (np.abs(p[:, 0]) < 0.6))):
        z = p[mask, 2]
        if len(z):
            out[name] = (round(float(z.min()), 3), round(float(np.median(z)), 3), round(float(z.max()), 3))
    out["lowest"] = round(float(p[:, 2].min()), 3)
    return out


# --------------------------------------------------------------------------- materials

def cover_material():
    name = "car_cover"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    L = SPEC["look"]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = kit.srgb(L["cover"])
    n, link = m.node_tree.nodes, m.node_tree.links.new
    bsdf = n["Principled BSDF"]
    uvn = n.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    # Plain weave: two perpendicular sets of fine threads (UVs are in metres of flat fabric).
    waves = []
    for axis in ("X", "Y"):
        w = n.new("ShaderNodeTexWave")
        w.bands_direction = axis
        w.wave_profile = "SIN"
        w.inputs["Scale"].default_value = L["weave_scale"]
        w.inputs["Distortion"].default_value = 0.6
        w.inputs["Detail"].default_value = 0.0
        link(uvn.outputs["UV"], w.inputs["Vector"])
        waves.append(w.outputs["Fac"])
    weave = n.new("ShaderNodeMath")
    weave.operation = "MULTIPLY"
    link(waves[0], weave.inputs[0])
    link(waves[1], weave.inputs[1])
    # Soft mottling so the big panels are not uniform.
    mott = n.new("ShaderNodeTexNoise")
    mott.inputs["Scale"].default_value = 3.0
    mott.inputs["Detail"].default_value = 4.0
    link(uvn.outputs["UV"], mott.inputs["Vector"])
    tone = n.new("ShaderNodeMapRange")
    tone.inputs["To Min"].default_value = 0.9
    tone.inputs["To Max"].default_value = 1.04
    link(mott.outputs["Fac"], tone.inputs["Value"])
    base = n.new("ShaderNodeMixRGB")
    base.blend_type = "MULTIPLY"
    base.inputs["Fac"].default_value = 1.0
    base.inputs["Color1"].default_value = kit.srgb(L["cover"])
    link(tone.outputs["Result"], base.inputs["Color2"])
    grime = n.new("ShaderNodeGroup")
    grime.node_tree = kit.grime_group()
    grime.inputs["Amount"].default_value = L["dust"]
    grime.inputs["Roughness"].default_value = L["cover_rough"]
    # Grubbier toward the hem (object Z is height above the floor).
    coord = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    link(coord.outputs["Object"], sep.inputs[0])
    band = n.new("ShaderNodeMapRange")
    band.inputs["From Min"].default_value = 0.35
    band.inputs["From Max"].default_value = 0.08
    link(sep.outputs["Z"], band.inputs["Value"])
    hem = n.new("ShaderNodeMixRGB")
    hem.inputs["Color2"].default_value = kit.srgb(L["hem_dark"])
    link(band.outputs["Result"], hem.inputs["Fac"])
    link(base.outputs["Color"], hem.inputs["Color1"])
    link(hem.outputs["Color"], grime.inputs["Color"])
    link(grime.outputs["Color"], bsdf.inputs["Base Color"])
    link(grime.outputs["Roughness"], bsdf.inputs["Roughness"])
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    bsdf.inputs["Sheen Roughness"].default_value = 0.6
    # Fine crumple from storage, about 3 cm across, under the weave.
    crumple = n.new("ShaderNodeTexNoise")
    crumple.inputs["Scale"].default_value = 33.0
    crumple.inputs["Detail"].default_value = 3.0
    link(uvn.outputs["UV"], crumple.inputs["Vector"])
    bump0 = n.new("ShaderNodeBump")
    bump0.inputs["Strength"].default_value = L["wrinkle_bump"]
    bump0.inputs["Distance"].default_value = 0.004
    link(crumple.outputs["Fac"], bump0.inputs["Height"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = L["weave_bump"]
    bump.inputs["Distance"].default_value = 0.0015
    link(weave.outputs[0], bump.inputs["Height"])
    link(bump0.outputs["Normal"], bump.inputs["Normal"])
    link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def tyre_material():
    name = "car_tyre"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    L = SPEC["look"]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = kit.srgb(L["tyre"])
    n, link = m.node_tree.nodes, m.node_tree.links.new
    bsdf = n["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = kit.srgb(L["tyre"])
    bsdf.inputs["Roughness"].default_value = 0.88
    # Tread blocks: angular bands around the axle (object X), only on the tread face.
    coord = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    link(coord.outputs["Object"], sep.inputs[0])
    ang = n.new("ShaderNodeMath")
    ang.operation = "ARCTAN2"
    link(sep.outputs["Z"], ang.inputs[0])
    link(sep.outputs["Y"], ang.inputs[1])
    # Stagger the blocks across the tread with the X coordinate.
    stag = n.new("ShaderNodeMath")
    stag.operation = "MULTIPLY_ADD"
    stag.inputs[1].default_value = 34.0
    link(sep.outputs["X"], stag.inputs[2])
    link(ang.outputs[0], stag.inputs[0])
    sq = n.new("ShaderNodeMath")
    sq.operation = "SINE"
    link(stag.outputs[0], sq.inputs[0])
    step = n.new("ShaderNodeMapRange")
    step.inputs["From Min"].default_value = -0.25
    step.inputs["From Max"].default_value = 0.25
    link(sq.outputs[0], step.inputs["Value"])
    rad = n.new("ShaderNodeVectorMath")
    rad.operation = "LENGTH"
    comb = n.new("ShaderNodeCombineXYZ")
    link(sep.outputs["Y"], comb.inputs["Y"])
    link(sep.outputs["Z"], comb.inputs["Z"])
    link(comb.outputs[0], rad.inputs[0])
    on_tread = n.new("ShaderNodeMapRange")
    on_tread.inputs["From Min"].default_value = SPEC["wheel"]["radius"] - 0.02
    on_tread.inputs["From Max"].default_value = SPEC["wheel"]["radius"] - 0.012
    link(rad.outputs["Value"], on_tread.inputs["Value"])
    h = n.new("ShaderNodeMath")
    h.operation = "MULTIPLY"
    link(step.outputs["Result"], h.inputs[0])
    link(on_tread.outputs["Result"], h.inputs[1])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.006
    link(h.outputs[0], bump.inputs["Height"])
    link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


# --------------------------------------------------------------------------- visible parts

def _revolve(name, profile, segments, material):
    """Revolve [(r, x), ...] around the X axis (closed loop of profile points)."""
    bm = bmesh.new()
    rings = []
    for k in range(segments):
        a = math.tau * k / segments
        rings.append([bm.verts.new((x, r * math.cos(a), r * math.sin(a))) for r, x in profile])
    n = len(profile)
    for k in range(segments):
        a, b = rings[k], rings[(k + 1) % segments]
        for i in range(n - 1):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh_obj(name, bm)
    ob.data.materials.append(material)
    kit.lib.shade_smooth(ob.data, 50)
    return ob


def tyre_mesh():
    w = SPEC["wheel"]
    r, hw, rr = w["radius"], w["width"] / 2, w["rim_r"]
    # Half profile from the bead out over the sidewall to the tread centre, with two circumferential grooves.
    half = [(rr, hw - 0.012), (rr + 0.012, hw + 0.002), (rr + 0.05, hw + 0.008), (r - 0.045, hw + 0.006),
            (r - 0.018, hw - 0.004), (r - 0.004, hw - 0.022), (r, hw - 0.04), (r, 0.062), (r - 0.012, 0.058),
            (r - 0.012, 0.046), (r, 0.042), (r, 0.0)]
    prof = half + [(rad, -x) for rad, x in reversed(half[:-1])]
    return _revolve("car_tyre", prof, w["segments"], tyre_material())


def rim_parts():
    w = SPEC["wheel"]
    rr, hw = w["rim_r"], w["width"] / 2
    mat = kit.flat("car_rim", SPEC["look"]["rim"], rough=0.4, metal=0.85)
    face = hw - 0.018
    # Outer lip, then a dish recessed toward the hub (profile closes on itself at the axle).
    prof = [(rr + 0.004, hw - 0.006), (rr - 0.006, face), (rr - 0.02, face - 0.01), (rr - 0.02, face - 0.04),
            (0.07, face - 0.05), (0.06, face - 0.03), (0.0, face - 0.025)]
    outer = _revolve("car_rim", prof, 40, mat)
    parts = [outer]
    for i in range(5):
        a = math.tau * i / 5
        sp = kit.box("car_spoke", (0.024, 0.04, rr - 0.075), material="trim", anchor="bottom")
        sp.data.materials[0] = mat
        sp.matrix_world = (Matrix.Translation((face - 0.022, 0, 0)) @ Matrix.Rotation(a, 4, "X")
                           @ Matrix.Translation((0, 0, 0.06)))
        parts.append(sp)
    return parts


def wheels():
    tyre = tyre_mesh()
    rim = kit.lib.merge(rim_parts(), "car_rim_src")
    rim.data.materials.clear()
    rim.data.materials.append(bpy.data.materials["car_rim"])
    out = []
    for i, c in enumerate(wheel_centres()):
        side = 1 if c[0] > 0 else -1
        flip = Matrix.Identity(4) if side > 0 else Matrix.Rotation(R(180), 4, "Z")
        for src, nm in ((tyre, "tyre"), (rim, "rim")):
            ob = bpy.data.objects.new(f"car_{nm}_{'fl fr rl rr'.split()[i]}", src.data)
            ob.matrix_world = Matrix.Translation(c) @ flip
            bpy.context.scene.collection.objects.link(ob)
            out.append(ob)
    bpy.context.view_layer.update()
    # Flatten the contact patch: anything below the floor sits on it.
    me = tyre.data
    for v in me.vertices:
        if v.co.z + c[2] < 0:
            v.co.z = -c[2]
    for o in (tyre, rim):
        bpy.data.objects.remove(o)
    return out


def underbody():
    """Dark stand-in for the real car under the cover: the body shell pulled in, with wheel arches cut out."""
    ob = body_shell(levels=1)
    ob.name = "car_underbody"
    disp = ob.modifiers.new("in", "DISPLACE")
    disp.strength = -0.03
    disp.mid_level = 0.0
    kit.lib.apply_modifiers(ob)
    w = SPEC["wheel"]
    for c in wheel_centres():
        cut = kit.cyl("arch", w["radius"] + 0.05, w["width"] + 0.2, loc=c, rot=(0, R(90), 0), segments=24,
                      anchor="center")
        mod = ob.modifiers.new("arch", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cut
        kit.lib.apply_modifiers(ob)
        bpy.data.objects.remove(cut)
    ob.data.materials.clear()
    ob.data.materials.append(kit.flat("car_under", SPEC["look"]["under"], rough=0.9))
    kit.lib.shade_smooth(ob.data, 40)
    return ob


def cover_object(v, t, uv):
    me = bpy.data.meshes.new("car_cover")
    me.from_pydata(v.tolist(), [], t.tolist())
    layer = me.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", uv.ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.materials.append(cover_material())
    me.update()
    ob = bpy.data.objects.new("car_cover", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# --------------------------------------------------------------------------- build

def build():
    t0 = time.time()
    stage = kit.arg("car-stage")
    objs = []
    if stage == "body":
        objs += collision_body()
        for o in objs:
            o.data.materials.append(kit.flat("car_clay", "#9a9a96", rough=0.8))
            kit.lib.shade_smooth(o.data, 40)
        objs += wheels()
    else:
        v, t, uv = cover_arrays(rebake=bool(kit.arg("rebake")))
        print(f"[car] cover {len(t)} tris, hem {hem_stats(v, t)}")
        lo, hi = v.min(axis=0), v.max(axis=0)
        print(f"[car] cover size x {hi[0] - lo[0]:.3f}  y {hi[1] - lo[1]:.3f}  z {lo[2]:.3f}..{hi[2]:.3f}")
        objs.append(cover_object(v, t, uv))
        objs += wheels()
        objs.append(underbody())
    m = place_matrix()
    for o in objs:
        o.matrix_world = m @ o.matrix_world
        kit.move_to(o, "car")
        kit.tag(o, **TAGS)
    bpy.context.view_layer.update()
    print(f"[car] build {time.time() - t0:.1f}s, {kit.tris(objs):,} triangles")
    return objs


if __name__ == "__main__":
    kit.reset()
    build()
