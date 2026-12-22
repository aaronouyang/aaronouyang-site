"""Free-standing and overhead fixtures that make the room read as a workshop.

Tripod work light with its floor cable, chain hoist on a trolley rail, neon sign, stencilled bay number,
painted hazard outline of the car bay, overhead services (duct, conduit, draped cables), floor drain and oil stain.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import kit
import plan
from kit import box, cyl, prism

R = math.radians
Z = Vector((0, 0, 1))
COL = "fixtures"

SPEC = {
    # ------------------------------------------------------------------ tripod work light
    "worklight": dict(
        base=(-0.15, 5.2), target=(1.2, 5.6, 0.7),
        hub_z=0.62, hub=(0.032, 0.08), collar_z=0.30, collar=(0.024, 0.04),
        foot_r=0.45, leg_r=0.011, leg_offsets=(0.0, 120.0, 240.0), foot=(0.018, 0.02), brace_t=0.5, brace_r=0.006,
        mast_z0=0.24, mast_split=1.06, mast_top=1.545, mast_r=(0.018, 0.0125), clamp=(0.024, 0.04),
        bar_z=1.565, bar_half=0.25, bar_r=0.011, head_off=0.17,
        stem_top=1.61, pivot_z=1.73, yoke_half=0.135,
        head=(0.24, 0.06, 0.19), lens=(0.205, 0.155), fins=9, fin=(0.004, 0.025, 0.17),
        handle=(0.07, 0.008), jbox=(0.07, 0.045, 0.11), jbox_z=0.86,
        color="#e0a800", lens_color="#fff4e0", lens_emit=22.0, rim=(0.012, 0.008),
        light_power=110.0, light_color="#ffd9a8", light_angle=75.0, light_blend=0.5, light_radius=0.08,
        cable_r=0.005, cable_off=0.045,
        # floor route of the cable, mast base to the left wall (z = cable radius, lying on the floor)
        cable_floor=[(-0.42, 5.06), (-0.78, 4.9), (-1.12, 4.98), (-1.32, 5.22), (-1.25, 5.5), (-1.42, 5.72),
                     (-1.78, 5.74), (-2.05, 5.5), (-2.45, 5.36), (-2.85, 5.46), (-3.15, 5.72), (-3.5, 5.82),
                     (-3.85, 5.74), (-4.2, 5.76), (-4.36, 5.77)],
        socket=dict(y=5.77, z=(0.30, 0.42), depth=0.045, width=0.08),
        plug=dict(depth=0.04, width=0.04, z=(0.33, 0.39)),
    ),
    # ------------------------------------------------------------------ chain hoist
    "hoist": dict(
        x=0.6, y=7.6, rail_y=(6.068, 8.332), rail_z=4.30, rail_h=0.15, flange=(0.09, 0.01), web_t=0.007,
        plate=(0.12, 0.008), plate_top=4.80,
        trolley_z=(4.20, 4.40), trolley_len=0.16, trolley_gap=0.052, wheel_r=0.028,
        body_z=4.0, body_r=0.13, body_x=(0.51, 0.69), wheel_cover=(0.15, 0.06), gear_cover=(0.115, 0.05),
        hook_bottom=2.75, hook=(0.035, 0.009), hook_arc=300.0, block=(0.06, 0.05, 0.09), shank=(0.01, 0.05),
        link=dict(r=0.0035, a=0.008, s=0.0085), link_pitch=0.026,
        hand_link=dict(r=0.0025, a=0.0055, s=0.006), hand_pitch=0.018, hand_spread=0.14, hand_bottom=1.46,
        paint="#c4561a",
    ),
    # ------------------------------------------------------------------ neon sign
    "neon": dict(
        centre=(3.4, 2.95), wall_y=12.0, standoff=0.040, tube_r=0.007, layer_gap=0.016,
        outline=(1.15, 0.5), corner=0.075,
        wrench=dict(length=0.84, half_w=0.022, head_r=0.07, slot=0.026, ring_r=0.052, hole_r=0.019,
                    rot=17.0, offset=(0.0, 0.0)),
        # lightning bolt outline (u, v) about the sign centre
        bolt=[(-0.07, 0.205), (0.075, 0.205), (0.015, 0.04), (0.11, 0.04), (-0.06, -0.205), (-0.005, -0.03),
              (-0.11, -0.03)],
        bolt_offset=(0.02, 0.0), bolt_scale=(1.45, 1.05), bolt_fillet=0.012,
        teal="#35e6d4", warm="#ff6a4d", emit=12.0,
        rails=dict(dz=0.12, h=0.022, t=0.012, half=0.55), standoff_step=0.24,
        transformer=dict(x=3.86, z=2.42, size=(0.2, 0.065, 0.12)),
        teal_light=dict(power=25.0, size=(1.2, 0.5), off=0.10),
        warm_light=dict(power=15.0, size=(0.6, 0.4), off=0.11),
    ),
    # ------------------------------------------------------------------ bay number
    "bay_number": dict(centre=(3.1, 1.55), y=11.9985, depth=0.003, height=0.85, width=0.47, gap=0.08,
                       stroke=0.12, chamfer=0.10, bridge=0.035, bowl=0.40, color="#d4a017", chip="#5b3328"),
    # ------------------------------------------------------------------ hazard outline
    "hazard": dict(band=0.10, z=0.002, stripe=0.07, seed=9, gaps_per_side=(1, 2), gap_len=(0.12, 0.4),
                   drop_stripe=0.04, yellow="#d9a514", black="#151515", chip="#6d6a64"),
    # ------------------------------------------------------------------ services
    "duct": dict(x=3.2, z=3.25, w=0.45, h=0.30, y0=1.0, y1=10.2, joint=1.25, flange=(0.02, 0.025),
                 riser_top=4.32, hanger_frac=(1 / 3, 2 / 3), strut_x=0.27, strut=(0.62, 0.04, 0.04),
                 channel=0.041, chord_bottom=3.54, rod_r=0.005, grilles=(4.8, 9.6), grille=(0.34, 0.24),
                 color="#8e9296"),
    "conduit": dict(radii=(0.0125, 0.0125, 0.01), z=(3.0, 3.065, 3.12), y=(0.3, 11.75), strut=0.041,
                    strut_step=1.2, boxes=(2.4, 5.4, 8.4), box=(0.095, 0.14, 0.22),
                    drop_y=5.4, drop_bottom=1.42, outlet=dict(z=(1.28, 1.42), y=0.12, d=0.07),
                    color="#868a8c"),
    # draped cables over the truss bottom chords: x, list of truss ys, sag per span
    "drapes": [(-1.3, [1.2, 3.6, 6.0], [0.30, 0.22]), (1.0, [6.0, 8.4, 10.8], [0.33, 0.2]),
               (-3.55, [3.6, 6.0], [0.42]), (2.2, [1.2, 3.6], [0.18])],
    "drape_r": 0.006, "chord_top": 3.70, "chord_half": 0.05, "tail": 0.28,
    # ------------------------------------------------------------------ floor extras
    "drain": dict(centre=(0.9, 2.6), size=0.4, frame=0.03, bar=0.012, pitch=0.03, h=0.002),
    "oil": dict(centre=(0.55, 3.95), r=0.19, stretch=1.45, rot=30.0, seed=4, z=0.001),
}


# --------------------------------------------------------------------------- helpers

def _done(ob, group):
    kit.tag(ob, group=group)
    kit.move_to(ob, COL)
    return ob


def _merge(objs, name, group):
    bpy.context.view_layer.update()
    return _done(kit.lib.merge(objs, name), group)


def _look(f):
    """Rotation whose local -Y points along f and local Z stays up."""
    f = Vector(f).normalized()
    right = Z.cross(f).normalized()
    up = right.cross(-f).normalized()
    return Matrix((right, -f, up)).transposed()


def _yaw(fwd):
    fwd = Vector((fwd.x, fwd.y, 0)).normalized()
    right = fwd.cross(Z).normalized()
    return Matrix((right, fwd, Z)).transposed()


def _place(ob, loc, rot3):
    ob.matrix_world = Matrix.Translation(Vector(loc)) @ rot3.to_4x4()
    return ob


def rod(name, a, b, r, mat, segs=12):
    a, b = Vector(a), Vector(b)
    d = b - a
    ob = cyl(name, r, d.length, material=mat, segments=segs)
    return _place(ob, a, d.to_track_quat("Z", "Y").to_matrix())


def obox(name, size, centre, rot3, mat, bevel=0.0):
    ob = box(name, size, material=mat, anchor="center", bevel=bevel)
    return _place(ob, centre, rot3)


def _dedupe(pts, closed, eps=1e-5):
    out = []
    for p in pts:
        p = Vector(p)
        if not out or (p - out[-1]).length > eps:
            out.append(p)
    if closed and len(out) > 2 and (out[0] - out[-1]).length < eps:
        out.pop()
    return out


def _sweep_bm(bm, pts, r, segs, closed):
    P = _dedupe(pts, closed)
    n = len(P)
    T = []
    for i in range(n):
        if closed:
            d = P[(i + 1) % n] - P[i - 1]
        else:
            d = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        T.append(d.normalized())
    ref = Z if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    N = [T[0].cross(ref).normalized()]
    for i in range(1, n):
        v = N[-1] - T[i] * N[-1].dot(T[i])
        N.append(v.normalized() if v.length > 1e-9 else N[-1])
    if closed:
        v = (N[-1] - T[0] * N[-1].dot(T[0])).normalized()
        ang = N[0].angle(v, 0.0)
        if N[0].cross(v).dot(T[0]) < 0:
            ang = -ang
        N = [Matrix.Rotation(-ang * i / n, 3, T[i]) @ N[i] for i in range(n)]
    rings = []
    for i in range(n):
        B = T[i].cross(N[i])
        rings.append([bm.verts.new(P[i] + r * (math.cos(a) * N[i] + math.sin(a) * B))
                      for a in (math.tau * j / segs for j in range(segs))])
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(segs):
            k = (j + 1) % segs
            bm.faces.new((a[j], a[k], b[k], b[j]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def sweep(name, paths, r, mat, segs=8, closed=False):
    """Round tube of radius r along each path (list of xyz points)."""
    bm = bmesh.new()
    for p in paths:
        _sweep_bm(bm, p, r, segs, closed)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return kit.lib.obj_from_bm(name, bm, mat, smooth=70)


def spline(ctrl, step=0.03, closed=False):
    """Catmull-Rom through the control points, sampled about every `step` metres."""
    P = [Vector(c) for c in ctrl]
    n = len(P)
    out = []
    for i in range(n if closed else n - 1):
        p0 = P[(i - 1) % n] if closed else P[max(i - 1, 0)]
        p1, p2 = P[i], P[(i + 1) % n]
        p3 = P[(i + 2) % n] if closed else P[min(i + 2, n - 1)]
        per = max(2, int(math.ceil((p2 - p1).length / step)))
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (3 * p1 - p0 - 3 * p2 + p3) * t3))
    if not closed:
        out.append(P[-1])
    return out


def fillet(pts, rad, n=5, closed=True):
    """Round every corner of a 2D polyline with a quadratic arc of about `rad`."""
    out = []
    m = len(pts)
    for i in range(m):
        P = Vector(pts[i])
        if not closed and i in (0, m - 1):
            out.append(P)
            continue
        A, C = Vector(pts[i - 1]), Vector(pts[(i + 1) % m])
        da, dc = A - P, C - P
        k = min(rad, 0.45 * da.length, 0.45 * dc.length)
        p0, p2 = P + da.normalized() * k, P + dc.normalized() * k
        for j in range(n + 1):
            t = j / n
            out.append((1 - t) ** 2 * p0 + 2 * (1 - t) * t * P + t * t * p2)
    return out


def arc2(c, r, a0, a1, n):
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def resample(pts, step):
    """Points every `step` along a polyline, with tangents."""
    P = [Vector(p) for p in pts]
    seg = [(P[i + 1] - P[i]).length for i in range(len(P) - 1)]
    total = sum(seg)
    out = []
    s = 0.0
    i, acc = 0, 0.0
    while s <= total + 1e-9:
        while i < len(seg) - 1 and acc + seg[i] < s:
            acc += seg[i]
            i += 1
        t = 0.0 if seg[i] == 0 else (s - acc) / seg[i]
        out.append((P[i].lerp(P[i + 1], min(max(t, 0.0), 1.0)), (P[i + 1] - P[i]).normalized()))
        s += step
    return out


def link_mesh(name, r, a, s, segs, mat):
    """One chain link: wire radius r swept round a stadium (half-circle radius a, straight 2s) in local XZ."""
    pts = []
    for cz, a0 in ((s, 0.0), (-s, math.pi)):
        for i in range(7):
            ang = a0 + math.pi * i / 6
            pts.append((a * math.cos(ang), 0.0, cz + a * math.sin(ang)))
    ob = sweep(name, [pts], r, mat, segs=segs, closed=True)
    return ob


def chain_along(proto, pts, pitch, group, ref=Vector((1, 0, 0))):
    """Links every `pitch` along the path, alternating 90 degrees. All share proto's mesh."""
    out = []
    for i, (p, t) in enumerate(resample(pts, pitch)):
        side = ref.cross(t)
        if side.length < 1e-6:
            side = Vector((0, 1, 0)).cross(t)
        side.normalize()
        nrm = t.cross(side)
        cols = (side, nrm, t) if i % 2 == 0 else (nrm, -side, t)
        ob = proto if i == 0 else bpy.data.objects.new(f"{proto.name}_{i:03d}", proto.data)
        if i:
            bpy.context.scene.collection.objects.link(ob)
        _place(ob, p, Matrix(cols).transposed())
        out.append(_done(ob, group))
    return out


def flat_faces(name, polys, mat):
    """Upward-facing polygons (lists of xyz) in one mesh."""
    bm = bmesh.new()
    for poly in polys:
        f = bm.faces.new([bm.verts.new(p) for p in poly])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    return kit.lib.obj_from_bm(name, bm, mat)


# --------------------------------------------------------------------------- materials

def materials():
    w, h, n = SPEC["worklight"], SPEC["hoist"], SPEC["neon"]
    kit.painted("fx_yellow", w["color"], rough=0.4, metal=0.0, chip_amount=0.55)
    kit.flat("fx_lens", w["lens_color"], rough=0.2, emit=w["lens_emit"], emit_color=w["light_color"])
    kit.flat("fx_rubber", "#0f0f10", rough=0.85)
    kit.flat("fx_black", "#141415", rough=0.5)
    kit.flat("fx_dark_metal", "#2b2c2e", rough=0.45, metal=0.8)
    kit.flat("fx_zinc", "#b8bcc0", rough=0.25, metal=1.0)
    kit.painted("fx_hoist", h["paint"], rough=0.5, metal=0.2, chip_amount=0.65)
    kit.flat("fx_chain", "#3b3a37", rough=0.38, metal=0.9)
    kit.flat("fx_neon_teal", n["teal"], rough=0.15, emit=n["emit"])
    kit.flat("fx_neon_warm", n["warm"], rough=0.15, emit=n["emit"])
    kit.painted("fx_transformer", "#4a4d50", rough=0.55, metal=0.3, chip_amount=0.2)
    b = SPEC["bay_number"]
    kit.painted("fx_stencil", b["color"], rough=0.8, chip=b["chip"], chip_amount=0.9)
    z = SPEC["hazard"]
    kit.painted("fx_hazard_yellow", z["yellow"], rough=0.6, chip=z["chip"], chip_amount=0.7)
    kit.painted("fx_hazard_black", z["black"], rough=0.6, chip=z["chip"], chip_amount=0.7)
    kit.painted("fx_galv", SPEC["duct"]["color"], rough=0.35, metal=1.0, chip="#6e6a62", chip_amount=0.15)
    kit.flat("fx_vent_dark", "#0b0b0b", rough=0.9)
    kit.painted("fx_conduit", SPEC["conduit"]["color"], rough=0.45, metal=0.7, chip_amount=0.2)
    kit.painted("fx_cast_iron", "#2a2826", rough=0.6, metal=0.5, chip="#5a3a22", chip_amount=0.5)
    kit.flat("fx_drain_hole", "#040404", rough=1.0)
    kit.flat("fx_oil", "#16110b", rough=0.15, alpha=0.45)


# --------------------------------------------------------------------------- 1. work light

def worklight():
    S = SPEC["worklight"]
    out = []
    C = Vector((*S["base"], 0.0))
    tgt = Vector(S["target"])
    fwd = Vector((tgt.x - C.x, tgt.y - C.y, 0)).normalized()
    yaw = _yaw(fwd)
    right = yaw.col[0]
    heading = math.degrees(math.atan2(fwd.y, fwd.x))
    parts = []
    # legs, feet, braces
    hr, hh = S["hub"]
    for k, off in enumerate(S["leg_offsets"]):
        a = R(heading + off)
        d = Vector((math.cos(a), math.sin(a), 0))
        top = C + d * hr + Z * S["hub_z"]
        foot = C + d * S["foot_r"] + Z * S["foot"][1]
        parts.append(rod("wl_leg", top, foot, S["leg_r"], "fx_yellow"))
        parts.append(obox("wl_hinge", (0.03, 0.026, 0.04), C + d * (hr + 0.004) + Z * S["hub_z"],
                          _yaw(d), "fx_black"))
        out.append(_done(cyl("wl_foot", S["foot"][0], S["foot"][1], loc=C + d * S["foot_r"],
                             material="fx_rubber", segments=12), "fixtures"))
        mid = top.lerp(foot, S["brace_t"])
        parts.append(rod("wl_brace", C + d * S["collar"][0] + Z * S["collar_z"], mid, S["brace_r"], "fx_yellow", 8))
    parts.append(cyl("wl_hub", hr, hh, loc=C + Z * (S["hub_z"] - hh / 2), material="fx_yellow", bevel=0.003))
    cr, ch = S["collar"]
    parts.append(cyl("wl_collar", cr, ch, loc=C + Z * (S["collar_z"] - ch / 2), material="fx_yellow"))
    # mast
    r0, r1 = S["mast_r"]
    parts.append(cyl("wl_mast", r0, S["mast_split"] - S["mast_z0"], loc=C + Z * S["mast_z0"], material="fx_yellow"))
    parts.append(cyl("wl_mast_in", r1, S["mast_top"] - S["mast_split"], loc=C + Z * S["mast_split"],
                     material="fx_zinc"))
    kr, kh = S["clamp"]
    parts.append(cyl("wl_clamp", kr, kh, loc=C + Z * (S["mast_split"] - kh / 2), material="fx_black"))
    knob_a = C + Z * S["mast_split"] - fwd * kr
    parts.append(rod("wl_knob_rod", knob_a, knob_a - fwd * 0.04, 0.005, "fx_zinc", 8))
    parts.append(rod("wl_knob", knob_a - fwd * 0.04, knob_a - fwd * 0.055, 0.014, "fx_black", 12))
    # tee, cross bar, carry handle
    bz = S["bar_z"]
    parts.append(obox("wl_tee", (0.05, 0.036, 0.045), C + Z * bz, yaw, "fx_yellow", bevel=0.003))
    parts.append(rod("wl_bar", C + Z * bz - right * S["bar_half"], C + Z * bz + right * S["bar_half"],
                     S["bar_r"], "fx_yellow"))
    for sx in (-1, 1):
        parts.append(cyl("wl_bar_cap", S["bar_r"] + 0.002, 0.012, material="fx_black", segments=12))
        _place(parts[-1], C + Z * bz + right * sx * S["bar_half"],
               (right * sx).to_track_quat("Z", "Y").to_matrix())
    hmaj, hmin = S["handle"]
    handle = kit.torus("wl_handle", hmaj, hmin, material="fx_black", major_seg=14, minor_seg=6, arc=math.pi)
    _place(handle, C + Z * bz, Matrix((right, Z, right.cross(Z))).transposed())
    parts.append(handle)
    # junction box on the back of the mast
    jw, jd, jh = S["jbox"]
    jc = C - fwd * (r0 + jd / 2) + Z * S["jbox_z"]
    parts.append(obox("wl_jbox", (jw, jd, jh), jc, yaw, "fx_black", bevel=0.004))
    out.append(_merge(parts, "worklight_stand", "fixtures"))

    # heads
    hw, hd, hhgt = S["head"]
    cords = []
    for i, sx in enumerate((-1, 1)):
        p = C + right * sx * S["head_off"]
        yoke = [rod("wl_stem", p + Z * bz, p + Z * S["stem_top"], 0.008, "fx_yellow", 10),
                obox("wl_yoke", (2 * S["yoke_half"] + 0.006, 0.03, 0.008), p + Z * (S["stem_top"] + 0.004), yaw,
                     "fx_yellow", bevel=0.002)]
        arm_h = S["pivot_z"] - S["stem_top"] + 0.02
        for sy in (-1, 1):
            yoke.append(obox("wl_arm", (0.006, 0.03, arm_h),
                             p + right * sy * S["yoke_half"] + Z * (S["stem_top"] + arm_h / 2), yaw, "fx_yellow"))
            k0 = p + right * sy * (S["yoke_half"] + 0.003) + Z * S["pivot_z"]
            yoke.append(rod("wl_pivot_knob", k0, k0 + right * sy * 0.018, 0.016, "fx_black", 12))
        out.append(_merge(yoke, f"worklight_yoke_{i}", "fixtures"))

        H = p + Z * S["pivot_z"]
        f = (tgt - H).normalized()
        local = [box("wl_housing", (hw, hd, hhgt), material="fx_yellow", anchor="center", bevel=0.006),
                 box("wl_lens", (S["lens"][0], 0.002, S["lens"][1]), loc=(0, -hd / 2 - 0.0005, 0),
                     material="fx_lens", anchor="center")]
        rw, rd = S["rim"]
        for sz in (-1, 1):
            local.append(box("wl_rim", (hw, rd, rw), loc=(0, -hd / 2 - rd / 2, sz * (hhgt - rw) / 2),
                             material="fx_yellow", anchor="center", bevel=0.002))
            local.append(box("wl_rim", (rw, rd, hhgt - 2 * rw), loc=(sz * (hw - rw) / 2, -hd / 2 - rd / 2, 0),
                             material="fx_yellow", anchor="center", bevel=0.002))
        fx, fy, fz = S["fin"]
        for j in range(S["fins"]):
            x = -hw / 2 + 0.015 + (hw - 0.03) * j / (S["fins"] - 1)
            local.append(box("wl_fin", (fx, fy, fz), loc=(x, hd / 2 + fy / 2 - 0.001, 0), material="fx_dark_metal",
                             anchor="center"))
        for sy in (-1, 1):
            hub = cyl("wl_head_hub", 0.014, 0.012, material="fx_black", segments=12, rot=(0, R(90 * sy), 0))
            hub.location = (sy * hw / 2, 0, 0)
            local.append(hub)
        gland = cyl("wl_gland", 0.006, 0.02, loc=(0, hd / 2, -0.07), rot=(R(-90), 0, 0), material="fx_black",
                    segments=8)
        local.append(gland)
        head = kit.lib.merge(local, f"worklight_head_{i}")
        rot = _look(f)
        _place(head, H, rot)
        out.append(_done(head, "fixtures"))
        lamp_loc = H + f * 0.04
        out.append(kit.spot_light(f"worklight_{i}", lamp_loc, tgt, S["light_power"], S["light_color"],
                                  angle=S["light_angle"], blend=S["light_blend"], radius=S["light_radius"]))
        g = H + rot @ Vector((0, hd / 2 + 0.02, -0.07))
        jtop = jc + Z * (jh / 2)
        cords.append(spline([g, g - fwd * 0.04 - Z * 0.06, C - fwd * 0.045 + right * sx * 0.03 + Z * 1.35,
                             C - fwd * 0.05 + right * sx * 0.015 + Z * (jtop.z + 0.06), jtop + right * sx * 0.015],
                            step=0.02))
    out.append(_done(sweep("worklight_cords", cords, 0.004, "fx_rubber", segs=6), "fixtures"))

    # main cable: down the back of the mast, across the floor to the wall socket
    cr_ = S["cable_r"]
    back = -fwd
    ctrl = [jc - Z * (jh / 2), C + back * S["cable_off"] + Z * 0.6, C + back * (S["cable_off"] + 0.005) + Z * 0.25,
            C + back * 0.09 + Z * 0.05, C + back * 0.2 + Z * cr_]
    ctrl += [Vector((x, y, cr_)) for x, y in S["cable_floor"]]
    so, pl = S["socket"], S["plug"]
    wx = -plan.ROOM["width"] / 2
    px = wx + so["depth"] + pl["depth"] / 2
    ctrl += [Vector((px + 0.02, so["y"], cr_ + 0.004)), Vector((px, so["y"], 0.06)),
             Vector((px, so["y"], 0.2)), Vector((px, so["y"], pl["z"][0]))]
    pts = spline(ctrl, step=0.025)
    for q in pts:
        q.z = max(q.z, cr_)
    out.append(_done(sweep("worklight_cable", [pts], cr_, "fx_rubber", segs=6), "fixtures"))
    sock = box("wl_socket", (so["depth"], so["width"], so["z"][1] - so["z"][0]),
               loc=(wx + so["depth"] / 2, so["y"], so["z"][0]), material="fx_transformer", bevel=0.004)
    plug = box("wl_plug", (pl["depth"], pl["width"], pl["z"][1] - pl["z"][0]),
               loc=(wx + so["depth"] + pl["depth"] / 2, so["y"], pl["z"][0]), material="fx_black", bevel=0.004)
    out.append(_merge([sock, plug], "worklight_socket", "fixtures"))
    return out


# --------------------------------------------------------------------------- 2. chain hoist

def hoist():
    S = SPEC["hoist"]
    out = []
    x, y = S["x"], S["y"]
    y0, y1 = S["rail_y"]
    L = y1 - y0
    ym = (y0 + y1) / 2
    fw, ft = S["flange"]
    z0 = S["rail_z"]
    rail = [box("rail_bf", (fw, L, ft), loc=(x, ym, z0), material="steel"),
            box("rail_web", (S["web_t"], L, S["rail_h"] - 2 * ft), loc=(x, ym, z0 + ft), material="steel"),
            box("rail_tf", (fw, L, ft), loc=(x, ym, z0 + S["rail_h"] - ft), material="steel")]
    pw, pt = S["plate"]
    for yy, sgn in ((y0, -1), (y1, 1)):
        rail.append(box("rail_plate", (pw, pt, S["plate_top"] - z0 + 0.01), loc=(x, yy + sgn * pt / 2, z0 - 0.01),
                        material="steel"))
        for bx in (-1, 1):
            for bz in (0.07, 0.38):
                bolt = cyl("rail_bolt", 0.008, 0.012, loc=(x + bx * 0.04, yy - sgn * 0.0, z0 + bz),
                           rot=(R(90 * -sgn), 0, 0), material="fx_dark_metal", segments=6)
                rail.append(bolt)
    out.append(_merge(rail, "hoist_rail", "fixtures"))

    # trolley
    tz0, tz1 = S["trolley_z"]
    g = S["trolley_gap"]
    tl = S["trolley_len"]
    tro = []
    for sx in (-1, 1):
        tro.append(box("tr_plate", (0.008, tl, tz1 - tz0), loc=(x + sx * (g + 0.004), y, tz0), material="fx_hoist",
                       bevel=0.002))
        for sy in (-1, 1):
            wz = z0 + ft + S["wheel_r"]
            wheel = cyl("tr_wheel", S["wheel_r"], 0.035, loc=(x + sx * 0.008, y + sy * 0.05, wz),
                        rot=(0, R(90 * sx), 0), material="fx_dark_metal", segments=16)
            tro.append(wheel)
            tro.append(cyl("tr_axle", 0.007, g - 0.04, loc=(x + sx * 0.043, y + sy * 0.05, wz),
                           rot=(0, R(90 * sx), 0), material="fx_zinc", segments=8))
    tro.append(box("tr_cross", (2 * g, 0.08, 0.04), loc=(x, y, tz0), material="fx_hoist", bevel=0.003))
    eye = kit.torus("tr_eye", 0.018, 0.006, material="fx_chain", major_seg=12, minor_seg=6)
    _place(eye, (x, y, tz0 - 0.012), Matrix.Rotation(R(90), 3, "Y"))
    tro.append(eye)
    out.append(_merge(tro, "hoist_trolley", "fixtures"))

    # body
    bz, br = S["body_z"], S["body_r"]
    bx0, bx1 = S["body_x"]
    wr, wt = S["wheel_cover"]
    gr, gt = S["gear_cover"]
    body = [cyl("ho_housing", br, bx1 - bx0, loc=(bx0, y, bz), rot=(0, R(90), 0), material="fx_hoist", segments=28,
                bevel=0.008),
            cyl("ho_wheel_cover", wr, wt, loc=(bx1, y, bz), rot=(0, R(90), 0), material="fx_hoist", segments=28,
                bevel=0.01),
            cyl("ho_gear_cover", gr, gt, loc=(bx0 - gt, y, bz), rot=(0, R(90), 0), material="fx_hoist", segments=24,
                bevel=0.008),
            box("ho_top_lug", (0.03, 0.05, 0.04), loc=(x, y, bz + br - 0.01), material="fx_hoist")]
    hook_top = kit.torus("ho_top_ring", 0.02, 0.006, material="fx_chain", major_seg=12, minor_seg=6)
    _place(hook_top, (x, y, bz + br + 0.03 + 0.008), Matrix.Rotation(R(90), 3, "X"))
    body.append(hook_top)
    body.append(box("ho_chain_guide", (0.05, 0.05, 0.03), loc=(x, y, bz - br - 0.005), material="fx_hoist"))
    for sy in (-1, 1):
        body.append(box("ho_hand_guide", (wt + 0.01, 0.03, 0.04), loc=(bx1 + wt / 2, y + sy * S["hand_spread"],
                                                                     bz - 0.075), material="fx_hoist"))
    out.append(_merge(body, "hoist_body", "fixtures"))

    # bottom block, hook, latch
    hr, hm = S["hook"]
    cz = S["hook_bottom"] + hr + hm
    shr, shl = S["shank"]
    bw, bd, bh = S["block"]
    blk_z = cz + hr + shl - 0.01
    hk = [box("hk_block", (bw, bd, bh), loc=(x, y, blk_z), material="fx_hoist", bevel=0.006),
          cyl("hk_shank", shr, shl, loc=(x, y, cz + hr - 0.005), material="fx_chain", segments=10),
          cyl("hk_swivel", shr + 0.006, 0.012, loc=(x, y, blk_z - 0.006), material="fx_chain", segments=12)]
    hook = kit.torus("hk_hook", hr, hm, material="fx_chain", major_seg=22, minor_seg=8, arc=R(S["hook_arc"]))
    hook.rotation_euler = (R(90), R(-90), 0)
    hook.location = (x, y, cz)
    hk.append(hook)
    tip = Vector((x + hr * math.cos(R(30)), y, cz + hr * math.sin(R(30))))
    hk.append(kit.sphere("hk_tip", hm * 1.1, loc=tip, material="fx_chain", u=10, v=6))
    a = Vector((x + 0.006, y, cz + hr - 0.004))
    b = tip + Vector((-0.004, 0, 0.004))
    hk.append(obox("hk_latch", (0.012, 0.003, (b - a).length), (a + b) / 2,
                   (b - a).to_track_quat("Z", "Y").to_matrix(), "fx_zinc"))
    out.append(_merge(hk, "hoist_hook", "fixtures"))

    # load chain and hand chain: shared-mesh links
    lk = S["link"]
    proto = _done(link_mesh("hoist_chain", lk["r"], lk["a"], lk["s"], 6, "fx_chain"), "fixtures")
    top = bz - br - 0.005
    out += chain_along(proto, [(x, y, top), (x, y, blk_z + bh)], S["link_pitch"], "fixtures")
    hl = S["hand_link"]
    hproto = _done(link_mesh("hoist_hand_chain", hl["r"], hl["a"], hl["s"], 5, "fx_chain"), "fixtures")
    hx = bx1 + wt / 2
    sp = S["hand_spread"]
    bot = S["hand_bottom"] + sp
    path = [(hx, y - sp, bz - 0.06), (hx, y - sp, bot)]
    path += [(hx, y - sp * math.cos(a), bot - sp * math.sin(a)) for a in (math.pi * i / 12 for i in range(1, 12))]
    path += [(hx, y + sp, bot), (hx, y + sp, bz - 0.06)]
    out += chain_along(hproto, path, S["hand_pitch"], "fixtures")
    return out


# --------------------------------------------------------------------------- 3. neon sign

def _wrench_paths(W):
    h = W["length"] / 2
    w, rh, s, rr = W["half_w"], W["head_r"], W["slot"], W["ring_r"]
    hc = (h - rh, 0.0)
    rc = (-h + rr, 0.0)
    a0 = math.pi - math.asin(w / rh)
    a1 = math.asin(s / rh)
    b0 = math.asin(w / rr)
    outline = arc2(hc, rh, a0, a1, 12)
    outline += [(hc[0] + 0.006, s), (hc[0] + 0.006, -s)]
    outline += arc2(hc, rh, -a1, -a0, 12)
    outline += arc2(rc, rr, -b0, -(math.tau - b0), 20)
    outline = fillet(outline, 0.008, 3)
    hole = arc2(rc, W["hole_r"], 0, math.tau, 16)[:-1]
    rot = Matrix.Rotation(R(W["rot"]), 2)
    off = Vector(W["offset"])
    return [[rot @ Vector(p) + off for p in path] for path in (outline, hole)]


def neon():
    S = SPEC["neon"]
    out = []
    cx, cz = S["centre"]
    r = S["tube_r"]
    y_back = S["wall_y"] - S["standoff"] - r
    y_front = y_back - S["layer_gap"]

    def world(path, yy):
        return [Vector((cx + p[0], yy, cz + p[1])) for p in path]

    ow, oh = S["outline"]
    rect = fillet([(-ow / 2, -oh / 2), (ow / 2, -oh / 2), (ow / 2, oh / 2), (-ow / 2, oh / 2)], S["corner"], 8)
    teal_paths = [world(rect, y_back)]
    wrench = [world(p, y_front) for p in _wrench_paths(S["wrench"])]
    bo = Vector(S["bolt_offset"])
    bs = S["bolt_scale"]
    bolt = [world([Vector(p) + bo for p in fillet([(u * bs[0], v * bs[1]) for u, v in S["bolt"]], S["bolt_fillet"], 4)],
                  y_back)]
    teal = _done(sweep("neon_teal", teal_paths, r, "fx_neon_teal", segs=8, closed=True), "neon")
    warm = _done(sweep("neon_warm", wrench + bolt, r, "fx_neon_warm", segs=8, closed=True), "neon")
    out += [teal, warm]

    # hardware: stand-offs with clips, backing rails, transformer and cables
    hw = []
    for path in teal_paths + wrench + bolt:
        for p, _t in resample(path + [path[0]], S["standoff_step"]):
            tube_back = p.y + r
            hw.append(rod("neon_standoff", (p.x, S["wall_y"], p.z), (p.x, tube_back + 0.002, p.z), 0.004,
                          "fx_zinc", 8))
            hw.append(rod("neon_clip", (p.x, tube_back + 0.006, p.z), (p.x, tube_back - 0.002, p.z), 0.0065,
                          "fx_black", 8))
    rl = S["rails"]
    for sz in (-1, 1):
        hw.append(box("neon_rail", (2 * rl["half"], rl["t"], rl["h"]),
                      loc=(cx, S["wall_y"] - rl["t"] / 2, cz + sz * rl["dz"] - rl["h"] / 2), material="fx_black"))
    T = S["transformer"]
    tw, td, th = T["size"]
    hw.append(box("neon_transformer", (tw, td, th), loc=(T["x"], S["wall_y"] - td / 2, T["z"]),
                  material="fx_transformer", bevel=0.005))
    ty = S["wall_y"] - 0.004
    lead = spline([(T["x"] - 0.05, S["wall_y"] - td / 2, T["z"] + th), (T["x"] - 0.06, ty - 0.01, T["z"] + th + 0.05),
                   (T["x"] - 0.08, ty, cz - rl["dz"] - rl["h"] / 2)], step=0.02)
    feed = spline([(T["x"] + tw / 2, ty - 0.012, T["z"] + 0.04), (T["x"] + tw / 2 + 0.08, ty, T["z"] + 0.05),
                   (T["x"] + tw / 2 + 0.14, ty, T["z"] + 0.2), (T["x"] + tw / 2 + 0.15, ty, 3.69)], step=0.03)
    hw.append(sweep("neon_cables", [lead, feed], 0.004, "fx_black", segs=6))
    out.append(_merge(hw, "neon_hardware", "fixtures"))

    for key, col, name in (("teal_light", S["teal"], "neon_teal_light"), ("warm_light", S["warm"], "neon_warm_light")):
        L = S[key]
        out.append(kit.area_light(name, (cx, S["wall_y"] - L["off"], cz), L["size"], L["power"], col,
                                  rot=(90, 0, 180)))
    return out


# --------------------------------------------------------------------------- 4. stencilled bay number

def bay_number():
    S = SPEC["bay_number"]
    H, W, t, c, g = S["height"], S["width"], S["stroke"], S["chamfer"], S["bridge"]
    zb = S["bowl"] * H
    m0, m1 = W / 2 - g / 2, W / 2 + g / 2
    zero_l = [(c, H), (m0, H), (m0, H - t), (t, H - t), (t, t), (m0, t), (m0, 0), (c, 0), (0, c), (0, H - c)]
    zero_r = [(W - x, z) for x, z in zero_l]
    nine_a = [(c, H), (m0, H), (m0, H - t), (t, H - t), (t, zb + t), (m0, zb + t), (m0, zb), (c, zb), (0, zb + c),
              (0, H - c)]
    nine_b = [(m1, H), (W - c, H), (W, H - c), (W, c), (W - c, 0), (m1, 0), (m1, t), (W - t, t), (W - t, zb),
              (m1, zb), (m1, zb + t), (W - t, zb + t), (W - t, H - t), (m1, H - t)]
    nine_c = [(0, c), (c, 0), (m0, 0), (m0, t), (0, t)]
    cx, cz = S["centre"]
    total = 2 * W + S["gap"]
    x0 = cx - total / 2
    z0 = cz - H / 2
    pieces = []
    for dx, shapes in ((x0, (zero_l, zero_r)), (x0 + W + S["gap"], (nine_a, nine_b, nine_c))):
        for prof in shapes:
            pieces.append(prism("bay09", prof, S["depth"], loc=(dx, S["y"], z0), material="fx_stencil"))
    return [_merge(pieces, "bay_number_09", "shell_decals")]


# --------------------------------------------------------------------------- 5. hazard outline

def _clip(poly, lo, hi):
    def cut(pts, keep, edge):
        res = []
        for i in range(len(pts)):
            a, b = pts[i - 1], pts[i]
            ia, ib = keep(a), keep(b)
            if ib:
                if not ia:
                    res.append(edge(a, b))
                res.append(b)
            elif ia:
                res.append(edge(a, b))
        return res

    def at(v):
        return lambda a, b: (v, a[1] + (b[1] - a[1]) * (v - a[0]) / (b[0] - a[0]))

    poly = cut(poly, lambda p: p[0] >= lo, at(lo))
    if poly:
        poly = cut(poly, lambda p: p[0] <= hi, at(hi))
    return poly


def hazard():
    S = SPEC["hazard"]
    B = plan.BAY
    bw, z, st = S["band"], S["z"], S["stripe"]
    rng = random.Random(S["seed"])
    x0, x1, y0, y1 = B["x0"], B["x1"], B["y0"], B["y1"]
    # (start, length, mapping (s, w) -> (x, y))
    sides = [
        (x1 - x0, lambda s, w: (x0 + s, y0 + w)),
        (x1 - x0, lambda s, w: (x0 + s, y1 - bw + w)),
        (y1 - y0 - 2 * bw, lambda s, w: (x0 + w, y0 + bw + s)),
        (y1 - y0 - 2 * bw, lambda s, w: (x1 - bw + w, y0 + bw + s)),
    ]
    polys = {0: [], 1: []}
    for length, to_xy in sides:
        gaps = []
        for _ in range(rng.randint(*S["gaps_per_side"])):
            gl = rng.uniform(*S["gap_len"])
            g0 = rng.uniform(0.3, length - gl - 0.3)
            gaps.append((g0, g0 + gl))
        cuts = sorted(gaps)
        runs, s = [], 0.0
        for g0, g1 in cuts:
            if g0 > s:
                runs.append((s, g0))
            s = max(s, g1)
        if s < length:
            runs.append((s, length))
        k = -2
        while k * st < length + bw:
            s0 = k * st
            para = [(s0, 0.0), (s0 + st, 0.0), (s0 + st + bw, bw), (s0 + bw, bw)]
            if rng.random() >= S["drop_stripe"]:
                for a, b in runs:
                    piece = _clip(para, a, b)
                    if len(piece) >= 3:
                        polys[k % 2].append([(*to_xy(s_, w_), z) for s_, w_ in piece])
            k += 1
    return [_done(flat_faces("hazard_yellow", polys[0], "fx_hazard_yellow"), "shell_decals"),
            _done(flat_faces("hazard_black", polys[1], "fx_hazard_black"), "shell_decals")]


# --------------------------------------------------------------------------- 6. services

def duct():
    S = SPEC["duct"]
    x, zc, w, h = S["x"], S["z"], S["w"], S["h"]
    zb = zc - h / 2
    y0, y1 = S["y0"], S["y1"]
    parts = [box("duct_run", (w, y1 - y0, h), loc=(x, (y0 + y1) / 2, zb), material="fx_galv", bevel=0.004)]
    fl, fd = S["flange"]
    y = y0 + S["joint"]
    while y < y1 - 0.2:
        parts.append(box("duct_joint", (w + 2 * fl, fd, h + 2 * fl), loc=(x, y, zb - fl), material="fx_galv",
                         bevel=0.003))
        y += S["joint"]
    # riser into the roof at the far end
    parts.append(box("duct_riser", (w, h, S["riser_top"] - zb), loc=(x, y1 + h / 2, zb), material="fx_galv",
                     bevel=0.004))
    parts.append(box("duct_joint", (w + 2 * fl, h + 2 * fl, fd), loc=(x, y1 + h / 2, zb + h + 0.05),
                     material="fx_galv", bevel=0.003))
    # end grille facing the front
    gw, gh = w - 0.06, h - 0.06
    parts.append(box("duct_end_frame", (w + 0.02, 0.014, h + 0.02), loc=(x, y0 - 0.007, zb - 0.01),
                     material="fx_galv", bevel=0.003))
    parts.append(box("duct_end_dark", (gw, 0.002, gh), loc=(x, y0 - 0.015, zb + 0.03), material="fx_vent_dark"))
    for i in range(7):
        parts.append(box("duct_end_louver", (gw, 0.016, 0.008),
                         loc=(x, y0 - 0.022, zb + 0.04 + (gh - 0.02) * i / 6), material="fx_galv"))
    # grilles in the bottom face
    gx, gy = S["grille"]
    for yy in S["grilles"]:
        parts.append(box("grille_frame", (gx, gy, 0.014), loc=(x, yy, zb - 0.014), material="fx_galv", bevel=0.002))
        parts.append(box("grille_dark", (gx - 0.04, gy - 0.04, 0.002), loc=(x, yy, zb - 0.016),
                         material="fx_vent_dark"))
        for i in range(9):
            parts.append(box("grille_louver", (gx - 0.04, 0.008, 0.016),
                             loc=(x, yy - (gy - 0.06) / 2 + (gy - 0.06) * i / 8, zb - 0.03), material="fx_galv"))
    # trapeze hangers: struts under the duct, rods up to two channels fixed under the truss chords
    ch = S["channel"]
    hang = []
    for sx in (-1, 1):
        hang.append(box("duct_channel", (ch, y1 + h - y0 + 0.1, ch),
                        loc=(x + sx * S["strut_x"], (y0 + y1 + h) / 2, S["chord_bottom"] - ch), material="steel"))
    bays = [y0] + plan.TRUSS_Y + [y1]
    sl, sd, sh = S["strut"]
    for a, b in zip(bays[:-1], bays[1:]):
        fracs = S["hanger_frac"] if b - a > 1.0 else (0.5,)
        for fr in fracs:
            yy = a + (b - a) * fr
            hang.append(box("duct_strut", (sl, sd, sh), loc=(x, yy, zb - sh), material="steel"))
            for sx in (-1, 1):
                rx = x + sx * S["strut_x"]
                hang.append(rod("duct_rod", (rx, yy, zb - sh - 0.012), (rx, yy, S["chord_bottom"] - ch),
                                S["rod_r"], "fx_zinc", 6))
                hang.append(box("duct_nut", (0.018, 0.018, 0.012), loc=(rx, yy, zb - sh - 0.012),
                                material="fx_zinc"))
    return [_merge(parts, "services_duct", "services"), _merge(hang, "services_duct_hangers", "services")]


def conduit():
    S = SPEC["conduit"]
    wx = -plan.ROOM["width"] / 2
    st = S["strut"]
    ya, yb = S["y"]
    parts = []
    xs = []
    for r, z in zip(S["radii"], S["z"]):
        px = wx + st + r
        xs.append(px)
        parts.append(cyl("conduit", r, yb - ya, loc=(px, ya, z), rot=(R(-90), 0, 0), material="fx_conduit",
                         segments=12))
    zlo, zhi = min(S["z"]) - 0.05, max(S["z"]) + 0.05
    y = ya + 0.3
    while y < yb:
        parts.append(box("conduit_strut", (st, st, zhi - zlo), loc=(wx + st / 2, y, zlo), material="steel"))
        for r, z, px in zip(S["radii"], S["z"], xs):
            clip = kit.torus("conduit_clip", r + 0.002, 0.0025, material="fx_zinc", major_seg=12, minor_seg=4,
                             arc=math.pi)
            _place(clip, (px, y, z), Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0))))
            parts.append(clip)
        y += S["strut_step"]
    bd, bw, bh = S["box"]
    for yy in S["boxes"]:
        parts.append(box("conduit_jbox", (bd, bw, bh), loc=(wx + bd / 2, yy, zlo + 0.02),
                         material="fx_conduit", bevel=0.005))
    # drop to the pegboard: from the lowest conduit down to an outlet box
    dy = S["drop_y"]
    r0, x0 = S["radii"][0], xs[0]
    top = zlo + 0.02
    parts.append(cyl("conduit_drop", r0, top - S["drop_bottom"], loc=(x0, dy, S["drop_bottom"]),
                     material="fx_conduit", segments=12))
    for zz in (top - 0.45, (top + S["drop_bottom"]) / 2, S["drop_bottom"] + 0.25):
        parts.append(box("conduit_strut", (st, 0.04, 0.04), loc=(wx + st / 2, dy, zz), material="steel"))
    O = S["outlet"]
    parts.append(box("conduit_outlet", (O["d"], O["y"], O["z"][1] - O["z"][0]),
                     loc=(wx + O["d"] / 2, dy, O["z"][0]), material="fx_conduit", bevel=0.005))
    parts.append(box("conduit_outlet_face", (0.004, O["y"] - 0.03, O["z"][1] - O["z"][0] - 0.03),
                     loc=(wx + O["d"] + 0.002, dy, O["z"][0] + 0.015), material="fx_black"))
    return [_merge(parts, "services_conduit", "services")]


def drapes():
    r = SPEC["drape_r"]
    zt = SPEC["chord_top"] + r
    hc = SPEC["chord_half"]
    paths = []
    for x, ys, sags in SPEC["drapes"]:
        pts = [Vector((x - 0.01, ys[0] - hc - 0.08, zt - SPEC["tail"])), Vector((x, ys[0] - hc - 0.02, zt - 0.06))]
        pts.append(Vector((x, ys[0] - hc, zt)))
        for i, (a, b) in enumerate(zip(ys[:-1], ys[1:])):
            pts.append(Vector((x, a + hc, zt)))
            n = 24
            for k in range(1, n):
                t = k / n
                wob = 0.03 * math.sin(math.pi * t) * (1 if i % 2 else -1)
                pts.append(Vector((x + wob, a + hc + (b - a - 2 * hc) * t, zt - 4 * sags[i] * t * (1 - t))))
            pts.append(Vector((x, b - hc, zt)))
        pts += [Vector((x, ys[-1] + hc, zt)), Vector((x, ys[-1] + hc + 0.02, zt - 0.06)),
                Vector((x + 0.01, ys[-1] + hc + 0.08, zt - SPEC["tail"]))]
        paths.append(pts)
    return [_done(sweep("services_cables", paths, r, "fx_rubber", segs=6), "services")]


# --------------------------------------------------------------------------- 7. floor extras

def floor_extras():
    D = SPEC["drain"]
    cx, cy = D["centre"]
    s, fr, h = D["size"], D["frame"], D["h"]
    parts = []
    for sx, sy, w, d in ((0, -1, s, fr), (0, 1, s, fr), (-1, 0, fr, s - 2 * fr), (1, 0, fr, s - 2 * fr)):
        parts.append(box("drain_frame", (w, d, h), loc=(cx + sx * (s - fr) / 2, cy + sy * (s - fr) / 2, 0),
                         material="fx_cast_iron"))
    inner = s - 2 * fr
    n = int(inner / D["pitch"])
    for i in range(n):
        xx = cx - inner / 2 + D["pitch"] * (i + 0.5)
        parts.append(box("drain_bar", (D["bar"], inner, h * 0.8), loc=(xx, cy, 0), material="fx_cast_iron"))
    parts.append(box("drain_hole", (inner, inner, 0.0006), loc=(cx, cy, 0), material="fx_drain_hole"))
    out = [_merge(parts, "floor_drain", "shell_decals")]

    O = SPEC["oil"]
    rng = random.Random(O["seed"])
    ph = [rng.uniform(0, math.tau) for _ in range(3)]
    rot = Matrix.Rotation(R(O["rot"]), 2)
    blob = []
    for i in range(28):
        a = math.tau * i / 28
        rr = O["r"] * (1 + 0.18 * math.sin(3 * a + ph[0]) + 0.1 * math.sin(5 * a + ph[1]) + 0.06 * math.sin(9 * a + ph[2]))
        p = rot @ Vector((rr * math.cos(a) * O["stretch"], rr * math.sin(a)))
        blob.append((O["centre"][0] + p.x, O["centre"][1] + p.y, O["z"]))
    drip = [(O["centre"][0] + 0.42 + 0.06 * math.cos(a), O["centre"][1] + 0.28 + 0.045 * math.sin(a), O["z"])
            for a in (math.tau * i / 12 for i in range(12))]
    out.append(_done(flat_faces("floor_oil_stain", [blob, drip], "fx_oil"), "shell_decals"))
    return out


# --------------------------------------------------------------------------- build

def build():
    materials()
    out = []
    for fn in (worklight, hoist, neon, bay_number, hazard, duct, conduit, drapes, floor_extras):
        objs = fn()
        meshes = [o for o in objs if o.type == "MESH"]
        print(f"[fixtures] {fn.__name__:13s} {len(objs):4d} objects {kit.tris(meshes):7,d} tris")
        out += objs
    bpy.context.view_layer.update()
    for name in ("worklight_stand", "worklight_head_0", "worklight_head_1", "hoist_body", "hoist_hook", "neon_teal",
                 "neon_warm", "bay_number_09", "hazard_yellow", "services_duct", "floor_drain"):
        ob = bpy.data.objects.get(name)
        if ob:
            lo, hi = kit.lib.bounds(ob)
            print(f"[fixtures] {name:18s} x {lo.x:6.3f}..{hi.x:6.3f}  y {lo.y:6.3f}..{hi.y:6.3f}  "
                  f"z {lo.z:6.3f}..{hi.z:6.3f}")
    return out
