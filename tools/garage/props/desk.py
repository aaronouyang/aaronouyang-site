"""Video corner, back left: stacked CRT televisions on the metal desk, a laptop, and a film camera on a tripod.

The desk, stool, cardboard box and boombox come from plan.PROPS. Set GARAGE_PREVIEW=1 to drop throwaway copies
of them into the part preview so things have something to rest on.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit
import plan

R = math.radians

SPEC = {
    "desk_top": 0.79,           # fallback when the desk object is not in the scene
    "desk_front_y": 10.722,     # front edge of the desk top
    "desk_left_x": -4.0,
    # Televisions: (asset, x, y, rz, resting on index or None for the desk).
    # Television_01 and television_02 both face local -Y; rz > 0 turns the screen toward +X.
    "tvs": [
        ("Television_01", -3.62, 11.36, 8.0, None),
        ("Television_01", -2.88, 11.30, 19.0, None),
        ("television_02", -3.63, 11.29, 11.0, 0),
        ("television_02", -2.93, 11.24, 13.0, 1),
    ],
    # Glass of each asset in its own frame: centre x, centre z, front-most y of the bulge, opening w, h.
    "glass": {
        "Television_01": dict(x=-0.065, z=0.258, y=-0.192, w=0.374, h=0.287),
        "television_02": dict(x=-0.0015, z=0.2575, y=-0.121, w=0.313, h=0.235),
    },
    "screen_proud": 0.002,
    "screen_fill": 0.96,        # fraction of the opening width the 4:3 quad covers
    "screen_color": "#62d8d2",
    "screen_emit": 1.5,         # 6.0 clips to white under AgX; 1.5 keeps the teal
    # Light in front of the stack, hidden from the camera.
    "glow": dict(loc=(-3.22, 10.98, 1.24), size=(0.9, 0.6), power=13.0, color="#58d6d0", rot=(90, 0, 200)),
    # Desk dressing.
    "laptop": dict(x=-2.42, y=10.96, rz=-8.0, scale=0.5, decimate=0.6),
    "laptop_glass": dict(x=0.0, z=0.3295, y=0.207, w=0.448, h=0.367),   # asset frame, before scale
    "laptop_emit": 1.5,
    # Rabbit-ear antenna on top of tv_2: base (w, d, h) offset back from centre, two rods spread from vertical.
    "antenna": dict(tv=2, base=(0.07, 0.045, 0.018), back=0.08, rod_len=0.36, rod_r=0.002, spread=24.0, lean=12.0),
    "gamepad": dict(x=-3.42, y=11.0, rz=14.0, decimate=0.5),
    "stationery": dict(x=-2.2, y=11.42, rz=-12.0, rx=90.0),   # scanned standing up; rx lays it flat
    # Tripod and camera.
    "tripod": dict(x=-1.75, y=10.35, head_top=1.25, hub_z=1.0, hub_r=0.045, hub_h=0.05, spread=0.44,
                   leg_r=(0.013, 0.0095), leg_split=0.52, collar=(0.017, 0.04), foot=(0.016, 0.025),
                   column_r=0.016, column_z0=0.86, pan=(0.034, 0.05), tilt=(0.075, 0.07, 0.035),
                   handle_len=0.36, handle_drop=30.0, handle_r=0.0075, grip=(0.012, 0.13), leg0_angle=-100.0,
                   color="#1d1e22"),
    "camera": dict(scale=1.75, rz=-100.0, decimate=0.45),   # 0.145 m tall as scanned, ~0.25 m after scale
    # Cables: radius and control points. "d" means rest on the desk top, "f" on the floor, a number is an explicit z.
    "cable_r": 0.005,
    "cables": {
        "cable_laptop": [(-2.30, 11.22, "d"), (-2.16, 11.05, "d"), (-2.13, 10.84, "d"), (-2.12, 10.745, "d"),
                         (-2.115, 10.708, 0.78), (-2.11, 10.70, 0.55), (-2.10, 10.69, 0.2), (-2.07, 10.62, "f"),
                         (-1.98, 10.50, "f"), (-1.90, 10.43, "f")],
        "cable_tvs": [(-3.55, 11.08, "d"), (-3.80, 11.02, "d"), (-3.94, 10.98, "d"), (-3.985, 10.97, "d"),
                      (-4.012, 10.96, 0.78), (-4.02, 10.95, 0.5), (-4.03, 10.9, 0.12), (-4.08, 10.75, "f"),
                      (-4.12, 10.3, "f"), (-4.0, 10.0, "f"), (-3.92, 9.89, 0.04)],
    },
    "security_cam": dict(x=-4.18, z=2.4, rz=0.0, decimate=0.4),
    "wall_back_y": 12.0,
}


# --------------------------------------------------------------------------- helpers

def _bvh(objs):
    verts, polys = [], []
    for ob in objs:
        m = ob.matrix_world
        base = len(verts)
        verts += [m @ v.co for v in ob.data.vertices]
        polys += [tuple(base + i for i in p.vertices) for p in ob.data.polygons]
    return BVHTree.FromPolygons(verts, polys) if polys else None


def _drop(ob, supports, fallback_z):
    """Lower ob straight down until it touches the supports (0 mm gap). Falls back to a plane at fallback_z."""
    bpy.context.view_layer.update()
    tree = _bvh(supports) if supports else None
    if tree is None:
        return kit.rest_on(ob, fallback_z)
    top = max(kit.lib.bounds(s)[1].z for s in supports)
    kit.rest_on(ob, top + 0.002)
    m = ob.matrix_world
    best = None
    for v in ob.data.vertices:
        w = m @ v.co
        hit, *_ = tree.ray_cast(w + Vector((0, 0, 1e-5)), Vector((0, 0, -1)))
        if hit is not None:
            dz = hit.z - w.z
            best = dz if best is None else max(best, dz)
    if best is None:
        return kit.rest_on(ob, fallback_z)
    ob.location.z += best
    bpy.context.view_layer.update()
    return ob


def _surface_z(tree, x, y, fallback):
    if tree is None:
        return fallback
    hit, *_ = tree.ray_cast(Vector((x, y, 3.0)), Vector((0, 0, -1)))
    return hit.z if hit is not None else fallback


def _quad_on(name, host, local, w, h, material):
    """Screen quad (0..1 UVs) placed in host's frame at the local point, facing host's -Y, world size w x h."""
    q = kit.lib.quad_uv(name, w, h, material=material)
    loc, rot, _ = host.matrix_world.decompose()
    q.matrix_world = Matrix.LocRotScale(host.matrix_world @ Vector(local), rot, (1, 1, 1))
    bpy.context.view_layer.update()
    return q


def _rod(name, a, b, r, material, segments=12):
    a, b = Vector(a), Vector(b)
    d = b - a
    ob = kit.cyl(name, r, d.length, loc=a, rot=d.to_track_quat("Z", "Y").to_euler(), material=material,
                 segments=segments)
    return ob


def _cable(name, pts, r, material):
    """Rubber cable swept along a NURBS through the control polygon (stays inside it, so no overshoot)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 2
    cu.use_fill_caps = True
    cu.resolution_u = 8
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1.0)
    sp.order_u = 3
    sp.use_endpoint_u = True
    cu.materials.append(material)
    tmp = bpy.data.objects.new(name + "_curve", cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    ob = bpy.data.objects.new(name, me)
    kit.collection("props").objects.link(ob)
    return ob


def _preview_props():
    """Throwaway copies of the plan.PROPS items around the desk, for the part preview only."""
    out = []
    for ident, x, y, z, rz, opt in plan.PROPS:
        if ident in ("metal_office_desk", "metal_stool_01", "boombox") or (ident == "cardboard_box_01" and y > 10):
            out.append(kit.asset(ident, loc=(x, y, z or 0.0), rz=rz, group="preview"))
    return out


# --------------------------------------------------------------------------- build

def build():
    S = SPEC
    preview = os.environ.get("GARAGE_PREVIEW") == "1"
    if preview:
        _preview_props()
    desk = bpy.data.objects.get("metal_office_desk")
    desk_tree = _bvh([desk]) if desk else None
    top = S["desk_top"]
    out = []

    # Materials.
    m_screen = kit.flat("tv_screen", S["screen_color"], emit=S["screen_emit"])
    m_laptop = kit.flat("laptop_screen", "#8fe6df", emit=S["laptop_emit"])
    m_metal = kit.painted("tripod_anodised", S["tripod"]["color"], rough=0.38, metal=0.85, grime=0.4,
                          chip="#5a5c60", chip_amount=0.2)
    m_rubber = kit.flat("desk_rubber", "#121212", rough=0.75)
    m_grip = kit.flat("tripod_grip", "#0d0d0e", rough=0.9)

    # Televisions, bottom row first so the top row can rest on them.
    tvs = []
    for i, (ident, x, y, rz, on) in enumerate(S["tvs"]):
        tv = kit.asset(ident, loc=(x, y, 0), rz=rz, group="hero_videos", name=f"tv_{i}")
        kit.tag(tv, hotspot="videos")
        _drop(tv, [tvs[on]] if on is not None else ([desk] if desk else []), top)
        tvs.append(tv)
        g = S["glass"][ident]
        w = g["w"] * S["screen_fill"]
        h = w * 3 / 4
        scr = _quad_on(f"screen_tv_{i}", tv, (g["x"], g["y"] - S["screen_proud"], g["z"]), w, h, "tv_screen")
        kit.tag(scr, group="screens", hotspot="videos")
        out += [tv, scr]

    A = S["antenna"]
    host = tvs[A["tv"]]
    bw, bd, bh = A["base"]
    hl, hh = kit.lib.bounds(host)
    base_pos = host.matrix_world @ Vector((0, A["back"], 0))
    base = kit.box("tv_antenna_base", (bw, bd, bh), loc=(base_pos.x, base_pos.y, hh.z + 0.01),
                   rot=host.rotation_euler, material="tripod_grip", bevel=0.004)
    _drop(base, [host], hh.z)
    rot = host.matrix_world.to_3x3().normalized()
    root = Vector(base.location) + Vector((0, 0, bh))
    ant = [base]
    for k, sgn in enumerate((-1, 1)):
        d = Vector((math.sin(R(A["spread"])) * sgn, math.sin(R(A["lean"])), math.cos(R(A["spread"]))))
        d = (rot @ d).normalized()
        a0 = root + rot @ Vector((sgn * bw * 0.25, 0, -0.004))
        ant.append(_rod(f"tv_antenna_{k}", a0, a0 + d * A["rod_len"], A["rod_r"], "tripod_anodised", segments=8))
        ant.append(kit.sphere(f"tv_antenna_tip_{k}", 0.0045, loc=a0 + d * A["rod_len"], material="tripod_anodised",
                              u=8, v=6))
    for o in ant:
        kit.tag(o, group="hero_videos", hotspot="videos")
    out += ant

    glow = S["glow"]
    light = kit.area_light("tv_glow", glow["loc"], glow["size"], glow["power"], glow["color"], rot=glow["rot"])
    light.visible_camera = False
    light.visible_glossy = False
    out.append(light)

    # Laptop, open, facing the stool.
    L = S["laptop"]
    lap = kit.asset("classic_laptop", loc=(L["x"], L["y"], 0), rz=L["rz"], scale=L["scale"], group="desk",
                    decimate=L["decimate"], name="laptop")
    _drop(lap, [desk] if desk else [], top)
    g = S["laptop_glass"]
    s = L["scale"]
    scr = _quad_on("screen_laptop", lap, (g["x"], g["y"] - S["screen_proud"] / s, g["z"]),
                   g["w"] * s * 0.97, g["h"] * s * 0.97, "laptop_screen")
    kit.tag(scr, group="screens", hotspot="videos")
    out += [lap, scr]

    G = S["gamepad"]
    pad = kit.asset("gamepad", loc=(G["x"], G["y"], 0), rz=G["rz"], group="desk", decimate=G["decimate"])
    _drop(pad, [desk] if desk else [], top)
    st = S["stationery"]
    sta = kit.asset("stationery_supplies", loc=(st["x"], st["y"], 0), rz=st["rz"], rx=st["rx"], group="desk")
    _drop(sta, [desk] if desk else [], top)
    out += [pad, sta]

    # Tripod.
    T = S["tripod"]
    c = Vector((T["x"], T["y"], 0))
    parts = []
    hub = kit.cyl("tripod_hub", T["hub_r"], T["hub_h"], loc=c + Vector((0, 0, T["hub_z"] - T["hub_h"] / 2)),
                  material="tripod_anodised", segments=24, bevel=0.004)
    parts.append(hub)
    fr, fh = T["foot"]
    for k in range(3):
        a = R(T["leg0_angle"] + 120 * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        top_pt = c + d * (T["hub_r"] * 0.8) + Vector((0, 0, T["hub_z"]))
        foot_pt = c + d * T["spread"] + Vector((0, 0, fh))
        mid = top_pt.lerp(foot_pt, T["leg_split"])
        parts.append(_rod(f"tripod_leg_{k}_upper", top_pt, mid, T["leg_r"][0], "tripod_anodised"))
        parts.append(_rod(f"tripod_leg_{k}_lower", mid, foot_pt, T["leg_r"][1], "tripod_anodised"))
        axis = (foot_pt - top_pt).normalized()
        cr, cl = T["collar"]
        parts.append(_rod(f"tripod_leg_{k}_collar", mid - axis * cl / 2, mid + axis * cl / 2, cr, "tripod_grip"))
        parts.append(kit.cyl(f"tripod_foot_{k}", fr, fh, loc=foot_pt - Vector((0, 0, fh)), material="desk_rubber",
                             segments=16, bevel=0.003))
    pan_r, pan_h = T["pan"]
    tw, td, th = T["tilt"]
    pan_z = T["head_top"] - th - pan_h
    parts.append(kit.cyl("tripod_column", T["column_r"], pan_z - T["column_z0"],
                         loc=c + Vector((0, 0, T["column_z0"])), material="tripod_anodised", segments=16))
    parts.append(kit.cyl("tripod_pan", pan_r, pan_h, loc=c + Vector((0, 0, pan_z)), material="tripod_anodised",
                         segments=24, bevel=0.003))
    cam_rz = S["camera"]["rz"]
    head = kit.box("tripod_tilt", (tw, td, th), loc=c + Vector((0, 0, pan_z + pan_h)),
                   rot=(0, 0, R(cam_rz)), material="tripod_anodised", bevel=0.004)
    parts.append(head)
    # Pan handle out the back, opposite the lens, angled down.
    back = Vector((-math.sin(R(cam_rz)), math.cos(R(cam_rz)), 0))
    h0 = c + Vector((0, 0, pan_z + pan_h + th / 2)) + back * (td / 2 - 0.005)
    hd = (back * math.cos(R(T["handle_drop"])) - Vector((0, 0, math.sin(R(T["handle_drop"]))))).normalized()
    h1 = h0 + hd * T["handle_len"]
    gr, gl = T["grip"]
    parts.append(_rod("tripod_handle", h0, h1, T["handle_r"], "tripod_anodised"))
    parts.append(_rod("tripod_grip", h1 - hd * gl, h1, gr, "tripod_grip", segments=14))
    for p in parts:
        kit.tag(p, group="desk")
    out += parts

    C = S["camera"]
    cam = kit.asset("vintage_video_camera", loc=(T["x"], T["y"], 0), rz=C["rz"], scale=C["scale"], group="desk",
                    decimate=C["decimate"], name="video_camera")
    kit.rest_on(cam, T["head_top"])
    out.append(cam)

    # Cables.
    r = S["cable_r"]
    for name, pts in S["cables"].items():
        co = []
        for x, y, z in pts:
            if z == "d":
                z = _surface_z(desk_tree, x, y, top) + r
            elif z == "f":
                z = r
            co.append((x, y, z))
        out.append(_cable(name, co, r, m_rubber))
    # Camera cable taped down leg 0 to the floor, then off toward the desk.
    a = R(T["leg0_angle"] + 120 * 2)
    d = Vector((math.cos(a), math.sin(a), 0))
    side = Vector((-d.y, d.x, 0)) * (T["leg_r"][0] + r)
    top_pt = c + d * (T["hub_r"] * 0.8) + Vector((0, 0, T["hub_z"]))
    foot_pt = c + d * T["spread"] + Vector((0, 0, fh))
    cam_lo, cam_hi = kit.lib.bounds(cam)
    pts = [Vector((T["x"], T["y"], 0)) + back * 0.06 + Vector((0, 0, T["head_top"] + 0.05)),
           c + back * 0.09 + Vector((0, 0, T["head_top"] - 0.06)),
           top_pt.lerp(foot_pt, 0.12) + side, top_pt.lerp(foot_pt, 0.6) + side, top_pt.lerp(foot_pt, 0.97) + side]
    end = foot_pt + d * 0.08
    pts += [Vector((end.x, end.y, r)), Vector((end.x + 0.15, end.y + 0.25, r))]
    out.append(_cable("cable_camera", [tuple(p) for p in pts], r, m_rubber))
    for o in out:
        if o.name.startswith("cable_"):
            kit.tag(o, group="desk")

    # Security camera high on the back wall, near the corner.
    sc = S["security_cam"]
    sec = kit.asset("security_camera_01", loc=(sc["x"], 0, sc["z"]), rz=sc["rz"], group="desk",
                    decimate=sc["decimate"])
    sec.location.y += S["wall_back_y"] - kit.lib.bounds(sec)[1].y
    bpy.context.view_layer.update()
    out.append(sec)

    if preview:
        _report(out, desk)
    return out


def _report(objs, desk):
    meshes = [o for o in objs if o.type == "MESH"]
    print(f"[desk] {len(meshes)} meshes, {kit.tris(meshes):,} triangles")
    for o in meshes:
        lo, hi = kit.lib.bounds(o)
        sz = hi - lo
        print(f"[desk] {o.name:22s} size {sz.x:.3f} x {sz.y:.3f} x {sz.z:.3f}  z {lo.z:.4f}..{hi.z:.4f}"
              f"  x {lo.x:.3f}..{hi.x:.3f}  y {lo.y:.3f}..{hi.y:.3f}")
    for o in meshes:
        if o.name.startswith("screen_"):
            m = o.matrix_world
            corners = [tuple(round(c, 4) for c in (m @ v.co)) for v in o.data.vertices]
            n = (m.to_3x3() @ o.data.polygons[0].normal).normalized()
            print(f"[desk] {o.name} corners {corners} normal {tuple(round(c, 3) for c in n)}")
    # Interpenetration between big pieces.
    check = [o for o in meshes if o.name.startswith(("tv_", "laptop", "gamepad", "stationery", "video_camera"))]
    if desk:
        check.append(desk)
    trees = {o.name: _bvh([o]) for o in check}
    for i, a in enumerate(check):
        for b in check[i + 1:]:
            hits = trees[a.name].overlap(trees[b.name])
            if hits:
                a.location.z += 0.001
                bpy.context.view_layer.update()
                lifted = len(_bvh([a]).overlap(trees[b.name]))
                a.location.z -= 0.001
                bpy.context.view_layer.update()
                print(f"[desk] overlap {a.name} / {b.name}: {len(hits)} triangle pairs, {lifted} after lifting "
                      f"{a.name} 1 mm")
