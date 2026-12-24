"""The covered car: a 2006 BMW Z4 M Roadster (E85) in winter storage, roof up, under a pale fabric dust cover.

Only the cover is built. The car is a rough shape for the cloth to fall on, thrown away afterwards: the cover
meets the floor all the way round, so nothing under it can be seen.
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
    # Soft top, windshield header to rear deck: (y, base half width, top half width, top z).
    "roof": dict(
        base_z=0.84,
        stations=[
            (0.17, 0.72, 0.60, 1.265), (0.32, 0.725, 0.605, 1.295), (0.50, 0.73, 0.605, 1.31), (0.70, 0.73, 0.60, 1.315),
            (0.90, 0.73, 0.595, 1.30), (1.10, 0.72, 0.585, 1.24), (1.27, 0.70, 0.57, 1.13), (1.43, 0.67, 0.55, 0.98),
            (1.50, 0.64, 0.53, 0.91),
        ],
        subsurf=2,
    ),
    "mirror": dict(x=0.875, y=0.047, z=0.945, r=0.08, scale=(1.05, 0.75, 0.75)),
    "wheel": dict(axle_f=-1.213, axle_r=1.284, track=1.50, radius=0.326, width=0.235),
    # Sheet, cut to reach `hem_z` above the floor all round (below zero, so it trails and the spare is trimmed)
    # plus `ease` of slack; ends rounded in plan. High friction stops it sliding off to one side.
    "cloth": dict(
        quad=0.035, hem_z=-0.12, ease=0.03, shift=-0.05, corner=0.9, corner_width=0.72, drop=0.05, frames=150,
        quality=8, mass=0.3, air=1.0, tension=15.0, compression=12.0, shear=10.0, bending=3.0,
        damping=5.0, bending_damping=0.5, collision_quality=4, distance=0.012, friction=40,
        self_collision=True, self_distance=0.008, self_friction=5.0,
    ),
    # After settling, everything below `ease_z` is stretched so the hem reaches the floor (a hair below, to seal it).
    "to_floor": dict(ease_z=0.60, trim_z=0.03, sink=0.004, spread=0.12),
    "cover_post": dict(subdivide=1, tris=40000, smooth=0.3, smooth_steps=2),
    "look": dict(cover="#938e82", cover_rough=0.92, weave_scale=260.0, weave_bump=0.08, wrinkle_bump=0.15,
                 hem_dark="#8f8a80", dust=0.45),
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


def _roof_section(y, wb, wt, top, zb):
    half = [(0.0, zb), (wb, zb), (wb, zb + 0.4 * (top - zb)), (wt + 0.05, top - 0.09), (wt, top - 0.035),
            (0.55 * wt, top - 0.008), (0.0, top)]
    pts = half + [(-x, z) for x, z in reversed(half[1:-1])]
    return [(x, y, z) for x, z in pts]


def roof_shell(col=None):
    c = SPEC["roof"]
    bm = bmesh.new()
    _loft(bm, [_roof_section(y, wb, wt, top, c["base_z"]) for y, wb, wt, top in c["stations"]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _subdivide(_mesh_obj("car_roof", bm, col), c["subsurf"])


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
    return [(sx * w["track"] / 2, y, w["radius"]) for y in (w["axle_f"], w["axle_r"]) for sx in (-1, 1)]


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
    return [body_shell(col), screen_shell(col), roof_shell(col), *mirrors(col), *wheel_colliders(col)]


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
    along = [line[0][1] - c["hem_z"]]
    for a, b in zip(line, line[1:]):
        along.append(along[-1] + math.dist(a, b))
    girth = np.array([drop(y) for y in ys])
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

    sheet = _sheet(col, colliders[:3])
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


def _border(t):
    """Points on the open edge of a triangle mesh."""
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    uniq, count = np.unique(e, axis=0, return_counts=True)
    return np.unique(uniq[count == 1])


def _largest_piece(t, n):
    root = np.arange(n)
    while True:  # every point takes the lowest label among its neighbours until nothing changes
        low = root[t].min(axis=1)
        new = root.copy()
        for k in range(3):
            np.minimum.at(new, t[:, k], low)
        if (new == root).all():
            break
        root = new
    labels, count = np.unique(root[t[:, 0]], return_counts=True)
    return root[t[:, 0]] == labels[count.argmax()]


def to_floor(v, t, uv):
    """Stretch the lowest part of the settled cover so it meets the floor everywhere, and trim what lies flat on it."""
    c = SPEC["to_floor"]
    hem = v[_border(t)]
    out = v.copy()
    for i in np.where(v[:, 2] < c["ease_z"])[0]:
        # Height of the hem nearby, weighted so neighbouring points agree.
        d = np.hypot(hem[:, 0] - v[i, 0], hem[:, 1] - v[i, 1])
        w = np.exp(-((d - d.min()) / c["spread"]) ** 2)
        h = float((hem[:, 2] * w).sum() / w.sum())
        out[i, 2] = c["ease_z"] - (c["ease_z"] - v[i, 2]) * c["ease_z"] / max(c["ease_z"] - h, 0.05)
    keep = out[t][:, :, 2].max(axis=1) > c["trim_z"]
    t, uv = t[keep], uv[keep]
    keep = _largest_piece(t, len(v))
    t, uv = t[keep], uv[keep]
    out[:, 2] = np.maximum(out[:, 2], c["sink"])
    out[_border(t), 2] = -c["sink"]
    used, t = np.unique(t, return_inverse=True)
    return out[used], t.reshape(-1, 3), uv


def cover_arrays(rebake=False):
    path = cache_path()
    if os.path.exists(path) and not rebake:
        d = np.load(path)
        if str(d["key"]) == spec_hash():
            return d["verts"], d["tris"], d["uvs"]
    v, t, uv = simulate()
    v, t, uv = to_floor(v, t, uv)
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


# --------------------------------------------------------------------------- visible parts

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
    else:
        v, t, uv = cover_arrays(rebake=bool(kit.arg("rebake")))
        print(f"[car] cover {len(t)} tris, hem {hem_stats(v, t)}")
        lo, hi = v.min(axis=0), v.max(axis=0)
        print(f"[car] cover size x {hi[0] - lo[0]:.3f}  y {hi[1] - lo[1]:.3f}  z {lo[2]:.3f}..{hi[2]:.3f}")
        objs.append(cover_object(v, t, uv))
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
