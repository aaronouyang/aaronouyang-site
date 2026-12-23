"""The covered car: a 2006 BMW Z4 M Roadster (E85) in winter storage, top down, under a pale fabric dust cover.

Only what shapes the cover is built, plus what shows below its hem: the wheels and a strip of Alpine White.
Sizes are measured from the maker's dimension drawing (4113 x 1781 mm, wheelbase 2497).

The cover is a real cloth simulation: a sheet cut to the car's own girth, dropped onto a code-built collision
body. The settled sheet is cached in cache/built/ keyed by a hash of the shape and cloth numbers, so a warm
build only loads it.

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
from mathutils.bvhtree import BVHTree  # noqa: E402

import kit  # noqa: E402
import plan  # noqa: E402

R = math.radians

SPEC = {
    "place": dict(x=plan.CAR["x"], y=plan.CAR["y"], rz=plan.CAR["rz"]),
    # Body loft, nose to tail: (y, half width, underside z, shoulder z, top-edge z, centreline crown z).
    "body": dict(
        stations=[
            (-2.075, 0.44, 0.25, 0.42, 0.57, 0.60),
            (-1.98, 0.66, 0.18, 0.48, 0.66, 0.70),
            (-1.88, 0.77, 0.17, 0.53, 0.71, 0.76),
            (-1.67, 0.855, 0.16, 0.61, 0.77, 0.83),
            (-1.213, 0.882, 0.16, 0.67, 0.83, 0.90),
            (-0.80, 0.890, 0.17, 0.70, 0.86, 0.925),
            (-0.50, 0.885, 0.17, 0.71, 0.87, 0.915),
            (0.00, 0.868, 0.17, 0.72, 0.87, 0.885),
            (0.60, 0.868, 0.17, 0.72, 0.87, 0.875),
            (1.00, 0.882, 0.17, 0.73, 0.89, 0.93),
            (1.284, 0.889, 0.18, 0.73, 0.91, 0.96),
            (1.60, 0.880, 0.20, 0.72, 0.905, 0.945),
            (1.84, 0.80, 0.22, 0.69, 0.885, 0.91),
            (1.965, 0.66, 0.24, 0.66, 0.89, 0.92),
            (2.00, 0.60, 0.25, 0.60, 0.80, 0.82),
            (2.06, 0.52, 0.28, 0.46, 0.56, 0.58),
        ],
        subsurf=2,
    ),
    # Windshield, a curved sheet: at its middle and at its corners, base and header (y, z), and half widths.
    "screen": dict(base_mid=(-0.50, 0.90), base_side=(-0.20, 0.86), top_mid=(0.195, 1.28), top_side=(0.235, 1.215),
                   half_base=0.72, half_top=0.60, thick=0.045),
    # The two roll hoops behind the seats.
    "hoops": dict(x=0.367, y=0.99, base_z=0.86, top_z=1.212, width=0.20, depth=0.07),
    "mirror": dict(x=0.875, y=0.047, z=0.945, r=0.08, scale=(1.05, 0.75, 0.75)),
    "wheel": dict(axle_f=-1.213, axle_r=1.284, track=1.50, radius=0.326, width=0.235, rim_r=0.2286, squash=0.008,
                  segments=56),
    # Sheet, cut to reach `hem_z` above the floor all round plus `ease` of slack; ends rounded in plan. The
    # elastic then lifts the hem by about 0.12, to the sills. `shift` cancels the slide back off the windshield.
    "cloth": dict(
        quad=0.035, hem_z=0.20, ease=0.03, shift=-0.14, corner=0.9, corner_width=0.80, drop=0.05, frames=150, elastic=(60, 120),
        quality=8, mass=0.3, air=1.0, tension=15.0, compression=12.0, shear=10.0, bending=2.0,
        damping=5.0, bending_damping=0.5, collision_quality=4, distance=0.012, friction=8.0,
        self_collision=True, self_distance=0.008, self_friction=5.0,
        hem_rows=4, hem_shrink=0.15,
    ),
    "cover_post": dict(subdivide=1, tris=40000, smooth=0.3, smooth_steps=2),
    "look": dict(cover="#938e82", cover_rough=0.92, weave_scale=260.0, weave_bump=0.08, wrinkle_bump=0.15,
                 hem_dark="#8f8a80", dust=0.45,
                 tyre="#141414", rim="#b9bcc0", rim_back="#1b1c1e", under="#0c0c0c", paint="#e9eae6"),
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


def screen_shell(col=None, n=12, m=6):
    """The windshield as a thick curved panel."""
    c = SPEC["screen"]
    bm = bmesh.new()
    def at(u, t):
        k = u * u
        base = [a + (b - a) * k for a, b in zip(c["base_mid"], c["base_side"])]
        top = [a + (b - a) * k for a, b in zip(c["top_mid"], c["top_side"])]
        x = u * (c["half_base"] + (c["half_top"] - c["half_base"]) * t)
        return Vector((x, base[0] + (top[0] - base[0]) * t, base[1] + (top[1] - base[1]) * t))
    front = [[bm.verts.new(at(2 * i / n - 1, j / m)) for i in range(n + 1)] for j in range(m + 1)]
    back = [[bm.verts.new(at(2 * i / n - 1, j / m) + Vector((0, c["thick"], -c["thick"] * 0.6)))
             for i in range(n + 1)] for j in range(m + 1)]
    for grid, flip in ((front, False), (back, True)):
        for j in range(m):
            for i in range(n):
                q = (grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
                bm.faces.new(tuple(reversed(q)) if flip else q)
    rim = ([(0, i) for i in range(n + 1)] + [(j, n) for j in range(1, m + 1)]
           + [(m, i) for i in range(n - 1, -1, -1)] + [(j, 0) for j in range(m - 1, 0, -1)])
    for (j, i), (l, k) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((front[j][i], back[j][i], back[l][k], front[l][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _subdivide(_mesh_obj("car_screen", bm, col), 1)


def hoops(col=None):
    h = SPEC["hoops"]
    out = []
    for side in (-1, 1):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(h["width"], h["depth"], h["top_z"] - h["base_z"]), verts=bm.verts)
        bmesh.ops.translate(bm, vec=(side * h["x"], h["y"], (h["top_z"] + h["base_z"]) / 2), verts=bm.verts)
        tops = [e for e in bm.edges if abs(e.verts[0].co.y - e.verts[1].co.y) > 0.01
                and min(v.co.z for v in e.verts) > h["top_z"] - 0.01]
        bmesh.ops.bevel(bm, geom=tops, offset=0.07, segments=5, affect="EDGES", profile=0.5)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.02, segments=2, affect="EDGES", profile=0.5)
        out.append(_mesh_obj("car_hoop", bm, col))
    return out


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
    return [body_shell(col), screen_shell(col), *hoops(col), *mirrors(col), *wheel_colliders(col)]


# --------------------------------------------------------------------------- cloth simulation

def _pattern(colliders):
    """Measure the car the way a tailor would. Returns, in metres: positions along the car, the length of cloth
    from the front hem to each, the girth from the centreline down to the hem at each, and the drop at the tail."""
    c = SPEC["cloth"]
    trees = [BVHTree.FromPolygons([v.co for v in o.data.vertices], [f.vertices[:] for f in o.data.polygons]) for o in colliders]

    def top(x, y):
        hits = [t.ray_cast(Vector((x, y, 3.0)), Vector((0, 0, -1)))[0] for t in trees]
        return max((h.z for h in hits if h), default=None)

    def hull(points):
        """Cloth bridges hollows: keep only the upper convex outline."""
        out = []
        for p in points:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) >= 0:
                out.pop()
            out.append(p)
        return out

    def drop(y):
        pts = [(x, top(x, y)) for x in np.linspace(0, 1.05, 106)]
        pts = hull([p for p in pts if p[1] is not None])
        run = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        return run + pts[-1][1] - c["hem_z"]

    ys = [y for y in np.linspace(-2.2, 2.2, 221) if top(0, y) is not None]
    line = [(y, top(0, y)) for y in ys]
    # Along the car only the cockpit is bridged, so walk the real outline but never dip below the span over it.
    header = max((p for p in line if p[0] < 0.5), key=lambda p: p[1])
    hoop = (SPEC["hoops"]["y"], SPEC["hoops"]["top_z"])
    span = lambda y: header[1] + (hoop[1] - header[1]) * (y - header[0]) / (hoop[0] - header[0])
    line = [(y, max(z, span(y)) if header[0] < y < hoop[0] else z) for y, z in line]
    along = [line[0][1] - c["hem_z"]]
    for a, b in zip(line, line[1:]):
        along.append(along[-1] + math.dist(a, b))
    girth = np.array([drop(y) for y in ys])
    open_ = (np.array(ys) > header[0]) & (np.array(ys) < hoop[0])
    girth[open_] = np.maximum(girth[open_], np.interp(np.array(ys)[open_], (header[0], hoop[0]),
                                                      (drop(header[0]), drop(hoop[0]))))
    return np.array(ys), np.array(along), girth, line[-1][1] - c["hem_z"]


def _sheet(col, colliders):
    c = SPEC["cloth"]
    ys, along, girth, tail = _pattern(colliders)
    length = along[-1] + tail + 2 * c["ease"]
    ny = round(length / c["quad"])
    widest = girth.max() + c["ease"]
    nx = 2 * round(widest / c["quad"])
    # Girth against distance along the cloth, smoothed: a cover is cut in long easy curves.
    s = np.linspace(0, length, ny + 1)
    half = np.interp(s - c["ease"], along, girth) + c["ease"]
    k = np.hanning(25)
    half = np.convolve(np.pad(half, 12, "edge"), k / k.sum(), "valid")
    # Round the corners in plan, or they trail on the floor.
    for i, d in enumerate(np.minimum(s, length - s)):
        if d < c["corner"]:
            t = 1 - d / c["corner"]
            half[i] *= c["corner_width"] + (1 - c["corner_width"]) * math.sqrt(1 - t * t)
    # Hang it so the point cut for the top of the windshield is above the windshield.
    peak = SPEC["screen"]["top_mid"]
    offset = peak[0] - (np.interp(peak[0], ys, along) + c["ease"]) + c["shift"]
    print(f"[car] pattern {length:.2f} m long, half widths {half.min():.2f}..{half.max():.2f}")
    top = peak[1]
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    grid = [[bm.verts.new((half[j] * (2 * i / nx - 1), offset + s[j], top + c["drop"]))
             for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for loop in f.loops:
                loop[uv].uv = (loop.vert.co.x + widest, loop.vert.co.y - offset)  # metres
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

    sheet = _sheet(col, colliders[:4])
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
        # The elastic only draws in once the sheet has settled, or it hauls itself off the car.
        for frame, v in ((1, 0.0), (c["elastic"][0], 0.0), (c["elastic"][1], c["hem_shrink"])):
            s.shrink_max = v
            s.keyframe_insert("shrink_max", frame=frame)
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
        sm.factor, sm.iterations = p["smooth"], p["smooth_steps"]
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
    dark = kit.flat("car_rim_back", SPEC["look"]["rim_back"], rough=0.6, metal=0.4)
    # Bright outer lip, a dark recessed dish behind the spokes, a bright hub.
    lip = [(rr + 0.004, hw - 0.006), (rr - 0.006, face), (rr - 0.02, face - 0.01), (rr - 0.024, face - 0.05)]
    dish = [(rr - 0.022, face - 0.045), (0.05, face - 0.075), (0.0, face - 0.075)]
    hub = [(0.062, face - 0.06), (0.058, face - 0.03), (0.03, face - 0.022), (0.0, face - 0.022)]
    parts = [_revolve("car_rim", lip, 40, mat), _revolve("car_rim_dish", dish, 40, dark),
             _revolve("car_rim_hub", hub, 24, mat)]
    # Cap, five bolts and the brake disc in the gloom behind.
    parts.append(kit.cyl("car_cap", 0.035, 0.012, loc=(face - 0.020, 0, 0), rot=(0, R(90), 0), segments=24, anchor="center"))
    parts.append(kit.cyl("car_disc", 0.172, 0.02, loc=(face - 0.072, 0, 0), rot=(0, R(90), 0), segments=40, anchor="center"))
    for i in range(5):
        a = math.tau * (i + 0.5) / 5
        parts.append(kit.cyl("car_bolt", 0.009, 0.016, loc=(face - 0.018, 0.048 * math.sin(a), 0.048 * math.cos(a)),
                             rot=(0, R(90), 0), segments=10, anchor="center"))
    for part, m in zip(parts[3:], [dark, kit.flat("car_disc", "#5a5c5e", rough=0.45, metal=0.8)] + [dark] * 5):
        part.data.materials.clear()
        part.data.materials.append(m)
    # Five pairs of slim spokes: close at the hub, opening slightly toward the lip.
    for i in range(10):
        a, k = math.tau * (i // 2) / 5, 1 if i % 2 else -1
        sp = kit.box("car_spoke", (0.028, 0.031, rr - 0.06), material="trim", anchor="bottom", bevel=0.004)
        sp.data.materials[0] = mat
        sp.matrix_world = (Matrix.Translation((face - 0.03, 0, 0)) @ Matrix.Rotation(a, 4, "X")
                           @ Matrix.Translation((0, k * 0.022, 0.045)) @ Matrix.Rotation(R(-5 * k), 4, "X"))
        parts.append(sp)
    return parts


def wheels():
    tyre = tyre_mesh()
    rim = kit.lib.merge(rim_parts(), "car_rim_src")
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
    """Stand-in for the real car under the cover: the body shell pulled in, arches cut out, painted, dark below."""
    ob = body_shell()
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
    ob.data.materials.append(kit.flat("car_paint", SPEC["look"]["paint"], rough=0.22))
    ob.data.materials.append(kit.flat("car_under", SPEC["look"]["under"], rough=0.9))
    # Paint on the outside of the bodywork; the floor pan and the insides of the arches stay dark.
    for f in ob.data.polygons:
        arch = any(abs(math.hypot(f.center.y - y, f.center.z - z) - w["radius"] - 0.05) < 0.012
                   for _, y, z in wheel_centres())
        inner = abs(f.center.x) < 0.70 and abs(f.normal.x) > 0.7 and abs(f.center.y) < 1.75
        f.material_index = 1 if f.normal.z < -0.6 or arch or inner else 0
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
