"""Workbench along the left wall: welded angle-iron bench, pegboard of hand tools, the PROJECTS blueprint
and the WRITING book pile.

Local work-arounds (kit has no helper for these):
- `_extract` cuts single items out of multi-item scans (book set, notepads, binder, stationery) and drops the
  clamp from the desk lamp, so they can be placed one by one.
- bench_vice_01 ships with a stray 2 m icosphere that kit.asset joins in and then rescales against; it is cut
  out again here and the vice is scaled back to its published size.
- `_wbounds` measures world bounds from vertices (bound_box corners overestimate rotated meshes), so every
  resting gap is exactly 0 mm.
- The pegboard material is a small custom node tree (hole grid + kit's grime group).
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import kit
import plan
from kit import R, box, cyl

B, P = plan.BENCH, plan.PEGBOARD
WALL = -plan.ROOM["width"] / 2  # left wall inner face, x = -4.5
TOP_Z = B["height"]

SPEC = dict(
    # --- bench (top spans x = B.x +- depth/2, y = y0..y1)
    top_thick=0.045,
    top_bevel=0.006,
    top_tint="#a38d78",      # weathered grey-brown
    top_value=0.6,
    overhang_x=0.025,        # top past the frame, front and back
    overhang_y=0.02,         # top past the frame, ends
    angle=0.05,              # steel angle flange width
    angle_t=0.005,           # steel angle thickness
    mid_leg_y=3.2,           # third pair of legs
    shelf_z=0.25,            # lower shelf surface
    shelf_thick=0.018,
    # --- pegboard
    peg_standoff=0.019,      # furring strips behind the board
    peg_thick=0.006,
    peg_frame_w=0.045,
    peg_frame_d=0.030,       # frame depth from the wall
    peg_pitch=0.0254,
    peg_hole=0.0034,         # hole radius
    peg_color="#b3a48a",
    hook_r=0.002,
    hook_len=0.05,
    hook_upturn=15,          # degrees
    hook_pair=0.04,          # spacing of the two pins under a hammer or axe head
    hook_under_head={"cross_pein_hammer": 0.032, "hatchet": 0.105},   # head depth below the tool top
    # tools: (asset, y centre, z of top, scale, in-plane tilt deg). Pose per asset in TOOL_POSE.
    tools=[
        # row 1: tops on z = 2.20 (the bolt cutters span all rows at the left end)
        ("bolt_cutters_01", 1.30, 2.20, 0.88, 1.5),
        ("combination_wrench", 1.52, 2.20, 0.92, 0), ("combination_wrench", 1.60, 2.20, 0.98, 0),
        ("combination_wrench", 1.68, 2.20, 1.04, 0), ("combination_wrench", 1.76, 2.20, 1.10, 0),
        ("combination_wrench", 1.84, 2.20, 1.15, 0),
        ("cross_pein_hammer", 2.02, 2.20, 1.05, 0),
        ("pipe_wrench", 2.22, 2.20, 1.00, 3),
        ("hatchet", 2.42, 2.20, 1.05, 0),
        ("adjustable_wrench", 2.62, 2.20, 1.12, 0),
        ("combination_wrench", 2.80, 2.20, 1.00, -3),
        ("pipe_wrench", 3.02, 2.20, 0.90, 0),
        ("cross_pein_hammer", 3.25, 2.20, 1.10, 0),
        ("tongue_groove_pliers", 3.50, 2.20, 1.05, 2),
        ("ratchet_wrench", 3.75, 2.20, 1.10, -4),
        ("adjustable_wrench", 4.02, 2.20, 1.00, 2),
        ("pipe_wrench", 4.30, 2.20, 1.12, -2),
        ("cross_pein_hammer", 4.62, 2.20, 0.95, 2),
        ("hatchet", 4.95, 2.20, 0.95, -2),
        # row 2: tops on z = 1.76..1.84
        ("screwdriver", 1.53, 1.76, 1.05, 0), ("flathead_screwdriver", 1.62, 1.76, 1.00, 0),
        ("screwdriver", 1.71, 1.76, 1.12, 0), ("flathead_screwdriver", 1.80, 1.76, 1.08, 0),
        ("pliers", 2.02, 1.84, 1.00, 0),
        ("ratchet_wrench", 2.42, 1.84, 0.95, 5),
        ("tongue_groove_pliers", 2.62, 1.84, 0.92, -2),
        ("pliers", 2.80, 1.82, 0.95, 0),
        ("adjustable_wrench", 3.25, 1.84, 1.00, -4),
        ("screwdriver", 3.48, 1.84, 0.95, 0),
        ("flathead_screwdriver", 4.33, 1.74, 1.05, 0),
        ("combination_wrench", 4.62, 1.84, 0.88, 0), ("combination_wrench", 4.70, 1.84, 0.94, 0),
        ("pliers", 5.06, 1.84, 1.05, 0),
        # row 3: tops on z = 1.40..1.53
        ("measuring_tape_01", 1.55, 1.40, 1.00, 0),
        ("pliers", 1.72, 1.47, 0.95, 4),
        ("handsaw_wood", 2.25, 1.53, 1.00, 12),
        ("hatchet", 2.80, 1.52, 0.92, 0),
        ("adjustable_wrench", 3.00, 1.50, 0.90, 4),
        ("ratchet_wrench", 3.15, 1.49, 1.00, 0),
        ("pliers", 3.30, 1.47, 1.00, -3),
        ("handsaw_wood", 3.95, 1.50, 0.95, -8),
        ("tongue_groove_pliers", 4.45, 1.49, 0.95, 0),
        ("adjustable_wrench", 4.62, 1.50, 0.95, 0),
        ("pliers", 4.98, 1.47, 1.00, 0),
        ("measuring_tape_01", 5.14, 1.45, 0.95, 0),
    ],
    # --- PROJECTS hotspot
    sheet_size=(0.90, 0.60),         # along the bench (y), across (x)
    sheet_center=(-4.00, 3.25),
    sheet_lift=0.002,
    curl_r=0.032, curl_turns=1.35, curl_shrink=0.55,
    roll=dict(x=-4.385, y=3.17, r=0.034, r_in=0.012, length=0.62),
    tape_top=(-3.70, 2.64, 115),     # x, y, rz
    pens=(-3.82, 3.87, 0),
    rule=dict(x=-3.75, y=3.25, rz=94, size=(0.30, 0.025, 0.0012)),   # steel rule along the foot of the sheet, clear of the drawing
    weight=dict(x=-4.24, y=2.90, rz=12, size=(0.05, 0.035, 0.028)),  # steel block holding the far corner
    pen_cup=(-4.34, 3.63, 20),
    lamp=dict(x=-4.12, y=3.86, rz=-130.0, base_r=0.075, base_h=0.022, base_off=-0.02),
    bulb_emit=30.0,
    light=dict(power=60, color="#ffc98a", angle=85, blend=0.5, radius=0.03),
    # --- WRITING hotspot
    book_cover_verts=300,    # an island this big is one book's cover
    book_decimate=0.45,
    # ids pick books from the set; jitter = rz degrees (+180: pages out); scale; push = sideways offset (m)
    books_stack=dict(x=-4.12, y=1.86, ids=[3, 12, 6, 14, 9, 16, 1, 19, 11],
                     jitter=[4, -9, 183, 12, -4, 188, -11, 7, -6],
                     scale=[1.12, 1.05, 1.0, 0.95, 1.08, 0.92, 1.0, 0.88, 0.9],
                     push=[0, 0.01, -0.005, 0.028, 0, -0.022, 0.005, 0, 0.01]),
    binder=(-3.80, 1.60, 97),
    notepad=(-3.79, 2.07, -8),
    notepad_rect=(0.03, 0.27, 0.0, 0.34),        # regions of the office_notepads layout (x0, x1, y0, y1)
    sticky_rect=(0.40, 0.50, -0.13, -0.04),
    sticky=(-3.98, 2.33, 14),
    thermos=(-4.33, 2.34, 30),
    # --- dressing on the top
    vice=(-3.76, 4.86, 90),
    drill=(-3.93, 4.40, 35),
    lube=(-4.37, 4.34, 0),
    parts_box=(-4.25, 4.12, 90, 0.5),       # cardboard_box_01 at half size as a small parts box
    loose_tools=[("pliers", -3.86, 2.42, 20), ("screwdriver", -3.75, 4.18, 65),
                 ("combination_wrench", -3.70, 4.52, -30)],
    spray_cans=(-4.33, 4.55, 12),
    oil_can=(-4.08, 4.66, -55),
    oil_tin=(-4.33, 4.89, 20),
    # --- lower shelf
    shelf_books=dict(x=-3.92, y=1.62, ids=[18, 4, 10, 7, 15, 2, 0, 13], jitter=[-5, 8, 182, 2, -7, 5, 186, -3],
                     scale=[1.15, 1.05, 1.1, 0.95, 1.0, 0.9, 1.05, 0.88],
                     push=[0, 0.02, 0, -0.015, 0, 0.01, -0.02, 0.005]),
    side_books=dict(x=-4.28, y=2.62, ids=[8, 17, 5], jitter=[80, 95, 262], scale=[1.0, 0.95, 1.05],
                    push=[0, 0.01, 0]),
    toolbox=(-4.06, 2.16, 90),
    crate=(-4.02, 2.75, 0),
    box=(-4.05, 3.78, 4),
    crate2=(-4.02, 4.62, 87),
)

# How each scanned tool hangs: rotation that puts its thin side on the board, head up, front to the room.
TOOL_POSE = {
    "combination_wrench": ("flat_y", 0.25),      # lies flat, long along y
    "tongue_groove_pliers": ("flat_y", 0.25),
    "adjustable_wrench": ("thin_y", 0.25),       # upright, thin along y
    "pipe_wrench": ("thin_y", 0.25),
    "ratchet_wrench": ("thin_y", 0.25),
    "pliers": ("thin_y", 0.25),
    "cross_pein_hammer": ("thin_y", 0.3),
    "screwdriver": ("thin_y", 0.25),
    "flathead_screwdriver": ("thin_y", 0.25),
    "bolt_cutters_01": ("thin_y", 0.3),
    "hatchet": ("thin_x", 0.3),
    "handsaw_wood": ("thin_x", 0.4),
    "measuring_tape_01": ("thin_x", 0.3),
}

BOARD_FRONT = WALL + SPEC["peg_standoff"] + SPEC["peg_thick"]

_made = []


def _keep(ob, group, hotspot=None):
    kit.tag(ob, group=group, hotspot=hotspot)
    kit.move_to(ob, "bench")
    _made.append(ob)
    return ob


# --------------------------------------------------------------------------- helpers

def _wbounds(ob):
    bpy.context.view_layer.update()
    me = ob.data
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    m = np.array(ob.matrix_world)
    w = co @ m[:3, :3].T + m[:3, 3]
    return Vector(w.min(0)), Vector(w.max(0))


def _set(ob, rot3, scale=1.0, loc=(0, 0, 0)):
    ob.matrix_world = Matrix.Translation(loc) @ rot3.to_4x4() @ Matrix.Scale(scale, 4)
    bpy.context.view_layer.update()


def _rest(ob, z):
    lo, _ = _wbounds(ob)
    ob.location.z += z - lo.z
    bpy.context.view_layer.update()
    return ob


def _extract(src, keep, name, recentre=True):
    """New object holding only the faces of src whose centre passes keep(centre); origin at base centre."""
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median())], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if recentre:
        xs = [v.co for v in bm.verts]
        lo = Vector((min(c.x for c in xs), min(c.y for c in xs), min(c.z for c in xs)))
        hi = Vector((max(c.x for c in xs), max(c.y for c in xs), max(c.z for c in xs)))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in src.data.materials:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if "asset" in src:
        ob["asset"] = src["asset"]
    return ob


def _source(ident, decimate=None):
    """Temporary placed copy of an asset, used only as an extraction source."""
    ob = kit.asset(ident, decimate=decimate, name=f"tmp_{ident}")
    return ob


def _drop(ob):
    bpy.data.objects.remove(ob)


def _bar(name, profile, origin, u, v, w, length, material):
    """Extrude a 2D profile [(a, b)] (a along u, b along v) from origin along w for length."""
    o, u, v, w = Vector(origin), Vector(u), Vector(v), Vector(w)
    bm = bmesh.new()
    base = [bm.verts.new(o + u * a + v * b) for a, b in profile]
    top = [bm.verts.new(o + u * a + v * b + w * length) for a, b in profile]
    n = len(profile)
    bm.faces.new(base)
    bm.faces.new(list(reversed(top)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((base[i], base[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.calc_length() > 0.04], offset=0.0012, segments=1,
                    affect="EDGES", profile=0.5)
    return kit.lib.obj_from_bm(name, bm, material)


def _angle_profile(a, t, su, sv, thick_u=None):
    """L section with its outer corner at (0, 0); flanges run toward +su (along u) and +sv (along v)."""
    tu = thick_u or t
    return [(0, 0), (su * a, 0), (su * a, sv * tu), (su * t, sv * tu), (su * t, sv * a), (0, sv * a)]


# --------------------------------------------------------------------------- materials

def _materials():
    kit.painted("bench_frame", "#2c363b", rough=0.45, metal=0.55, chip="#5b4433", chip_amount=0.5, grime=1.0)
    kit.textured("bench_top", "plywood", tile=1.1, tint=SPEC["top_tint"], value=SPEC["top_value"], bump=0.35,
                 grime=1.6, rough=1.0, rough_add=0.1)
    kit.textured("bench_pegframe", "plywood", tile=0.9, tint="#b48d64", value=0.6, bump=0.2, grime=1.0)
    kit.flat("bench_hook", "#8d9194", rough=0.35, metal=1.0)
    kit.flat("bench_blueprint", "#1d4f8c", rough=0.85)
    kit.flat("bench_blueprint_back", "#cfd9e2", rough=0.85)
    kit.painted("bench_lamp_base", "#2a2826", rough=0.5, metal=0.3, grime=0.6)
    kit.flat("bench_lamp_bulb", "#ffd9a8", emit=SPEC["bulb_emit"], emit_color="#ffd29a")
    _pegboard_material()


def _pegboard_material():
    name = "bench_pegboard"
    if name in bpy.data.materials:
        return
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    n, link = tree.nodes, tree.links.new
    bsdf = n["Principled BSDF"]
    coord = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / SPEC["peg_pitch"],) * 3
    link(coord.outputs["Object"], mp.inputs["Vector"])
    # Board lies in the object's YZ plane: holes on a square grid there.
    sep = n.new("ShaderNodeSeparateXYZ")
    link(mp.outputs["Vector"], sep.inputs[0])

    def centred(sock):
        f = n.new("ShaderNodeMath")
        f.operation = "FRACT"
        link(sock, f.inputs[0])
        s = n.new("ShaderNodeMath")
        s.operation = "SUBTRACT"
        link(f.outputs[0], s.inputs[0])
        s.inputs[1].default_value = 0.5
        return s.outputs[0]

    comb = n.new("ShaderNodeCombineXYZ")
    link(centred(sep.outputs["Y"]), comb.inputs["Y"])
    link(centred(sep.outputs["Z"]), comb.inputs["Z"])
    ln = n.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    link(comb.outputs[0], ln.inputs[0])
    hole = n.new("ShaderNodeMapRange")
    r = SPEC["peg_hole"] / SPEC["peg_pitch"]
    hole.inputs["From Min"].default_value = r
    hole.inputs["From Max"].default_value = r * 0.8
    link(ln.outputs["Value"], hole.inputs["Value"])  # 1 inside a hole
    mix = n.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = kit.srgb(SPEC["peg_color"])
    mix.inputs["Color2"].default_value = kit.srgb("#141210")
    link(hole.outputs["Result"], mix.inputs["Fac"])
    g = n.new("ShaderNodeGroup")
    g.node_tree = kit.grime_group()
    g.inputs["Amount"].default_value = 0.9
    g.inputs["Roughness"].default_value = 0.75
    link(mix.outputs["Color"], g.inputs["Color"])
    link(g.outputs["Color"], bsdf.inputs["Base Color"])
    link(g.outputs["Roughness"], bsdf.inputs["Roughness"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.003
    inv = n.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    link(hole.outputs["Result"], inv.inputs[1])
    link(inv.outputs[0], bump.inputs["Height"])
    link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    m.diffuse_color = kit.srgb(SPEC["peg_color"])


# --------------------------------------------------------------------------- bench

def _bench_extents():
    x0, x1 = B["x"] - B["depth"] / 2, B["x"] + B["depth"] / 2
    fx0, fx1 = x0 + SPEC["overhang_x"], x1 - SPEC["overhang_x"]
    fy0, fy1 = B["y0"] + SPEC["overhang_y"], B["y1"] - SPEC["overhang_y"]
    return x0, x1, fx0, fx1, fy0, fy1


def _bench():
    s = SPEC
    a, t = s["angle"], s["angle_t"]
    x0, x1, fx0, fx1, fy0, fy1 = _bench_extents()
    under = TOP_Z - s["top_thick"]
    top = box("bench_top", (x1 - x0, B["y1"] - B["y0"], s["top_thick"]), loc=(B["x"], (B["y0"] + B["y1"]) / 2, under),
              material="bench_top", bevel=s["top_bevel"], bevel_segments=2)
    _keep(top, "bench")
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)

    def frame_ring(z_top, tag, inset=0.0):
        """Four angles with the horizontal flange at z_top, vertical flange hanging down, outside faces out."""
        out = []
        # long rails (along y): front (x = fx1) and back (x = fx0)
        for xx, su in ((fx1 - inset, -1), (fx0 + inset, 1)):
            prof = _angle_profile(a, t, su, -1)
            out.append(_bar(f"bench_rail_{tag}", prof, (xx, fy0 + 0.003 + inset, z_top), X, Z, Y,
                            fy1 - fy0 - 0.006 - 2 * inset, "bench_frame"))
        # end rails (along x), a hair thicker so the long rails' ends hide inside them
        for yy, su in ((fy0 + inset, 1), (fy1 - inset, -1)):
            prof = _angle_profile(a, t + 0.001, su, -1, thick_u=t + 0.001)
            out.append(_bar(f"bench_rail_{tag}", prof, (fx0 + 0.001 + inset, yy, z_top + 0.0005), Y, Z, X,
                            fx1 - fx0 - 0.002 - 2 * inset, "bench_frame"))
        return out

    for o in frame_ring(under, "top"):
        _keep(o, "bench")
    shelf_rail_top = s["shelf_z"] - s["shelf_thick"]
    for o in frame_ring(shelf_rail_top, "shelf", inset=t + 0.001):
        _keep(o, "bench")
    # legs: steel angle, outer corner on the frame corner, floor to the top rail
    leg_h = under - a
    for yy, sv in ((fy0, 1), (s["mid_leg_y"], 1), (fy1, -1)):
        for xx, su in ((fx1, -1), (fx0, 1)):
            prof = _angle_profile(a, t, su, sv)
            _keep(_bar("bench_leg", prof, (xx, yy, 0.0), X, Y, Z, leg_h, "bench_frame"), "bench")
            _keep(box("bench_foot", (0.07, 0.07, 0.004), loc=(xx + su * 0.025, yy + sv * 0.025, 0.0),
                      material="bench_frame", bevel=0.001), "bench")
    # shelf boards, split at the middle legs (whose cross flange would cut them)
    sx0, sx1 = fx0 + t + 0.002, fx1 - t - 0.002
    for ya, yb in ((fy0 + t + 0.002, s["mid_leg_y"] - 0.002), (s["mid_leg_y"] + t + 0.002, fy1 - t - 0.002)):
        _keep(box("bench_shelf", (sx1 - sx0, yb - ya, s["shelf_thick"]), loc=((sx0 + sx1) / 2, (ya + yb) / 2,
                  shelf_rail_top), material="osb", bevel=0.002), "bench")


# --------------------------------------------------------------------------- pegboard

def _pegboard():
    s = SPEC
    ym, h = (P["y0"] + P["y1"]) / 2, P["z1"] - P["z0"]
    length = P["y1"] - P["y0"]
    board = box("bench_pegboard", (s["peg_thick"], length, h),
                loc=(WALL + s["peg_standoff"] + s["peg_thick"] / 2, ym, P["z0"]), material="bench_pegboard")
    _keep(board, "bench")
    fw, fd = s["peg_frame_w"], s["peg_frame_d"]
    fx = WALL + fd / 2
    for name, size, loc in (
        ("bench_pegframe", (fd, length, fw), (fx, ym, P["z1"] - fw)),
        ("bench_pegframe", (fd, length, fw), (fx, ym, P["z0"])),
        ("bench_pegframe", (fd, fw, h - 2 * fw), (fx, P["y0"] + fw / 2, P["z0"] + fw)),
        ("bench_pegframe", (fd, fw, h - 2 * fw), (fx, P["y1"] - fw / 2, P["z0"] + fw)),
    ):
        _keep(box(name, size, loc=loc, material="bench_pegframe", bevel=0.004), "bench")


def _tool_rotation(ident):
    pose = TOOL_POSE["handsaw_wood" if ident == "handsaw_vertical" else ident][0]
    if ident == "handsaw_vertical":
        return Matrix.Rotation(R(90), 3, "X")                   # handle (+y) up
    if pose == "flat_y":
        return Matrix.Rotation(R(90), 3, "Z") @ Matrix.Rotation(R(90), 3, "X")
    if pose == "thin_y":
        return Matrix.Rotation(R(90), 3, "Z")
    return Matrix.Identity(3)


def _tools():
    s = SPEC
    boxes = []
    for i, (ident, y, ztop, scale, tilt) in enumerate(s["tools"]):
        asset = "handsaw_wood" if ident == "handsaw_vertical" else ident
        ob = kit.asset(asset, decimate=TOOL_POSE[asset][1], name=f"bench_tool_{asset}", group="bench")
        rot = Matrix.Rotation(R(tilt), 3, "X") @ _tool_rotation(ident)
        _set(ob, rot, scale)
        lo, hi = _wbounds(ob)
        ob.location += Vector((BOARD_FRONT - lo.x, y - (lo.y + hi.y) / 2, ztop - hi.z))
        lo, hi = _wbounds(ob)
        boxes.append((ob, lo, hi))
        _keep(ob, "bench")
    # measure: overlaps between tools on the board, and gaps to the board
    inner = (P["y0"] + s["peg_frame_w"], P["y1"] - s["peg_frame_w"], P["z0"] + s["peg_frame_w"],
             P["z1"] - s["peg_frame_w"])
    for k, (ob, lo, hi) in enumerate(boxes):
        if lo.y < inner[0] or hi.y > inner[1] or lo.z < inner[2] or hi.z > inner[3]:
            print(f"[bench] WARN tool {ob.name} outside the board: y {lo.y:.3f}..{hi.y:.3f} z {lo.z:.3f}..{hi.z:.3f}")
        for ob2, lo2, hi2 in boxes[k + 1:]:
            if lo.y < hi2.y and lo2.y < hi.y and lo.z < hi2.z and lo2.z < hi.z:
                print(f"[bench] note bbox overlap {ob.name} y{(lo.y + hi.y) / 2:.2f} / {ob2.name} y{(lo2.y + hi2.y) / 2:.2f}")
    gaps = [lo.x - BOARD_FRONT for _, lo, _ in boxes]
    print(f"[bench] {len(boxes)} tools on the pegboard, board gap {min(gaps) * 1000:.2f}..{max(gaps) * 1000:.2f} mm")
    # hooks: hammers and axes sit on a pair of straight pins under the head; everything else gets a pin on
    # either side of its upper part where there is room (wire pins with a slight upturn)
    r = s["hook_r"]
    hooks = 0

    def pin(yh, zh, tilt):
        nonlocal hooks
        _keep(cyl("bench_hook", r, s["hook_len"], loc=(BOARD_FRONT, yh, zh), rot=(0, R(tilt), 0),
                  material="bench_hook", segments=8), "bench")
        hooks += 1

    for (ob, lo, hi), spec in zip(boxes, s["tools"]):
        head = s["hook_under_head"].get(spec[0])
        if head:
            yc = ob.matrix_world.translation.y
            zh = hi.z - head * spec[3] - r
            for dy in (-s["hook_pair"] / 2, s["hook_pair"] / 2):
                pin(yc + dy, zh, 90)
            continue
        zh = hi.z - 0.3 * (hi.z - lo.z)
        for yh in (lo.y - 0.007, hi.y + 0.007):
            clear = all(not (lo2.y - r - 0.002 < yh < hi2.y + r + 0.002 and lo2.z - 0.01 < zh < hi2.z + 0.01)
                        for _, lo2, hi2 in boxes)
            if clear and inner[0] < yh < inner[1]:
                pin(yh, zh, 90 - s["hook_upturn"])
    print(f"[bench] {hooks} hooks")


# --------------------------------------------------------------------------- PROJECTS

def _curl(name, x0, x1, y_edge, z, material):
    """Paper strip continuing the sheet past y_edge and rolling up on itself."""
    s = SPEC
    r0, turns, shrink = s["curl_r"], s["curl_turns"], s["curl_shrink"]
    steps = 40
    bm = bmesh.new()
    rows = []
    for i in range(steps + 1):
        th = turns * math.tau * i / steps
        rr = r0 * (1 - shrink * th / (turns * math.tau))
        py, pz = y_edge + rr * math.sin(th), z + r0 - rr * math.cos(th)
        rows.append((bm.verts.new((x0, py, pz)), bm.verts.new((x1, py, pz))))
    for (a0, a1), (b0, b1) in zip(rows, rows[1:]):
        bm.faces.new((a0, a1, b1, b0))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.0006)
    ob = kit.lib.obj_from_bm(name, bm, material, smooth=60)
    return ob


def _projects():
    s = SPEC
    group, hot = "hero_projects", "projects"
    L, W = s["sheet_size"]
    cx, cy = s["sheet_center"]
    zs = TOP_Z + s["sheet_lift"]
    # Readable from the room: u runs along +y, v runs toward the wall (-x).
    sheet = kit.lib.quad_uv("sheet_blueprint", L, W, loc=(cx, cy, zs), rot=(R(-90), 0, R(90)),
                            material="bench_blueprint")
    _keep(sheet, group, hot)
    curl = _curl("bench_blueprint_curl", cx - W / 2, cx + W / 2, cy + L / 2, zs, "bench_blueprint")
    _keep(curl, group, hot)
    rl = s["roll"]
    roll = kit.lib.ring("bench_blueprint_roll", rl["r_in"], rl["r"], -rl["length"] / 2, rl["length"] / 2,
                        material="bench_blueprint_back", segments=28, loc=(rl["x"], rl["y"], 0))
    roll.rotation_euler = (R(90), 0, 0)
    _rest(roll, TOP_Z)
    _keep(roll, group, hot)
    # tape measure, stationery (pens laid flat, pencil cup upright)
    x, y, rz = s["tape_top"]
    tape = kit.asset("measuring_tape_01", loc=(x, y, 0), rz=rz, name="bench_tape", decimate=0.5)
    _keep(_rest(tape, TOP_Z), group, hot)
    rl = s["rule"]
    rule = box("bench_steel_rule", rl["size"], loc=(rl["x"], rl["y"], zs), rot=(0, 0, R(rl["rz"])),
               material="bench_hook", bevel=0.0004)
    _keep(rule, group, hot)
    wt = s["weight"]
    weight = box("bench_paper_weight", wt["size"], loc=(wt["x"], wt["y"], zs), rot=(0, 0, R(wt["rz"])),
                 material="bench_frame", bevel=0.003)
    _keep(weight, group, hot)
    src = _source("stationery_supplies")
    pens = _extract(src, lambda c: c.x < 0.045, "bench_pens")
    cup = _extract(src, lambda c: c.x >= 0.045 and c.z < 0.03, "bench_pen_cup")  # leaves out a floating eraser
    _drop(src)
    x, y, rz = s["pens"]
    _set(pens, Matrix.Rotation(R(rz), 3, "Z") @ Matrix.Rotation(R(-90), 3, "X"), 1.0, (x, y, 0))
    _keep(_rest(pens, TOP_Z), group, hot)
    x, y, rz = s["pen_cup"]
    _set(cup, Matrix.Rotation(R(rz), 3, "Z"), 1.0, (x, y, 0))
    _keep(_rest(cup, TOP_Z), group, hot)
    # desk lamp: drop its clamp, stand it on a cast base at the back of the bench
    lp = s["lamp"]
    src = _source("desk_lamp_arm_01", decimate=0.45)
    lamp = _extract(src, lambda c: c.z > 0.004, "bench_desk_lamp", recentre=False)
    _drop(src)
    post_lo, _ = _wbounds(lamp)
    rot = Matrix.Rotation(R(lp["rz"]), 3, "Z")
    base_c = Vector((lp["x"], lp["y"], TOP_Z))
    off = rot @ Vector((0, lp["base_off"], 0))
    base = cyl("bench_lamp_base", lp["base_r"], lp["base_h"], loc=base_c + off, material="bench_lamp_base",
               segments=28, bevel=0.004)
    _keep(base, group, hot)
    _set(lamp, rot, 1.0, (lp["x"], lp["y"], TOP_Z + lp["base_h"] - post_lo.z))
    slot = [i for i, m in enumerate(lamp.data.materials) if m and m.name.endswith("_light")]
    for i in slot:
        lamp.material_slots[i].link = "OBJECT"
        lamp.material_slots[i].material = bpy.data.materials["bench_lamp_bulb"]
    _keep(lamp, group, hot)
    # bulb centre in world space -> spot light just in front of it, aimed at the sheet
    me = lamp.data
    idx = slot[0] if slot else 0
    vs = {v for p in me.polygons if p.material_index == idx for v in p.vertices}
    bulb = sum((lamp.matrix_world @ me.vertices[v].co for v in vs), Vector()) / max(len(vs), 1)
    target = Vector((cx, cy, TOP_Z))
    pos = bulb + (target - bulb).normalized() * 0.05
    li = s["light"]
    light = kit.spot_light("bench_desklamp", pos, target, li["power"], li["color"], angle=li["angle"],
                           blend=li["blend"], radius=li["radius"])
    _made.append(light)
    print(f"[bench] desk lamp bulb at {tuple(round(v, 3) for v in bulb)}, light at {tuple(round(v, 3) for v in pos)}")


# --------------------------------------------------------------------------- books

_book_parts = None


def _decimate(ob, ratio):
    mod = ob.modifiers.new("dec", "DECIMATE")
    mod.ratio = ratio
    with bpy.context.temp_override(active_object=ob, object=ob, selected_objects=[ob]):
        bpy.ops.object.modifier_apply(modifier=mod.name)


def _books():
    """Cut the encyclopedia set (20 upright books in a row along x) into one mesh per book.

    Each book's cover is one large connected island; faces go to the book whose cover span holds them."""
    global _book_parts
    if _book_parts is None:
        src = _source("book_encyclopedia_set_01")
        bm = bmesh.new()
        bm.from_mesh(src.data)
        bm.verts.ensure_lookup_table()
        seen = np.zeros(len(bm.verts), dtype=bool)
        covers = []
        for v in bm.verts:
            if seen[v.index]:
                continue
            seen[v.index] = True
            stack, xs = [v], []
            while stack:
                cur = stack.pop()
                xs.append(cur.co.x)
                for e in cur.link_edges:
                    o = e.other_vert(cur)
                    if not seen[o.index]:
                        seen[o.index] = True
                        stack.append(o)
            if len(xs) >= SPEC["book_cover_verts"]:
                covers.append((min(xs), max(xs)))
        bm.free()
        covers.sort()
        merged = []
        for lo, hi in covers:  # a book's page block sits inside its cover's span: merge overlapping spans
            if merged and lo < merged[-1][1]:
                merged[-1] = (merged[-1][0], max(hi, merged[-1][1]))
            else:
                merged.append((lo, hi))
        covers = merged
        cuts = [-1.0] + [(a[1] + b[0]) / 2 for a, b in zip(covers, covers[1:])] + [1.0]
        _book_parts = []
        for i in range(len(cuts) - 1):
            a, b = cuts[i], cuts[i + 1]
            ob = _extract(src, lambda c, a=a, b=b: a < c.x < b, f"book_{i}")
            _decimate(ob, SPEC["book_decimate"])
            bpy.context.scene.collection.objects.unlink(ob)
            _book_parts.append(ob)
        _drop(src)
        print(f"[bench] book set split into {len(_book_parts)} books")
    return _book_parts


def _book(i, name):
    part = _books()[i % len(_books())]
    ob = bpy.data.objects.new(name, part.data)
    bpy.context.scene.collection.objects.link(ob)
    ob["asset"] = "book_encyclopedia_set_01"
    return ob


def _stack(spec, z0, name, group, hot=None):
    """Books lying flat, spines toward the room, each resting on the one below."""
    z = z0
    out = []
    for k, (i, jit) in enumerate(zip(spec["ids"], spec["jitter"])):
        ob = _book(i, f"{name}_{k}")
        # Laid on the back cover, so the spine lettering reads the right way up from the room.
        rot = Matrix.Rotation(R(90 + jit), 3, "Z") @ Matrix.Rotation(R(-90), 3, "Y")
        dx = 0.006 * math.sin(k * 2.3) + spec.get("push", [0] * 20)[k]
        dy = 0.008 * math.cos(k * 1.7)
        _set(ob, rot, spec.get("scale", [1.0] * 20)[k])
        lo, hi = _wbounds(ob)
        ob.location += Vector((spec["x"] + dx - (lo.x + hi.x) / 2, spec["y"] + dy - (lo.y + hi.y) / 2, 0))
        _rest(ob, z)
        z = _wbounds(ob)[1].z
        out.append(_keep(ob, group, hot))
    return out


def in_rect(c, r):
    return r[0] < c.x < r[1] and r[2] < c.y < r[3]


def _writing():
    s = SPEC
    group, hot = "hero_writing", "writing"
    _stack(s["books_stack"], TOP_Z, "bench_book", group, hot)
    src = _source("binder_notebook", decimate=0.6)
    binder = _extract(src, lambda c: c.x > 0.25, "bench_binder")
    _drop(src)
    x, y, rz = s["binder"]
    _set(binder, Matrix.Rotation(R(rz), 3, "Z"), 1.0, (x, y, 0))
    _keep(_rest(binder, TOP_Z), group, hot)
    src = _source("office_notepads")
    pad = _extract(src, lambda c: in_rect(c, s["notepad_rect"]), "bench_notepad")
    sticky = _extract(src, lambda c: in_rect(c, s["sticky_rect"]), "bench_sticky_notes")
    _drop(src)
    for ob, key in ((pad, "notepad"), (sticky, "sticky")):
        x, y, rz = s[key]
        _set(ob, Matrix.Rotation(R(rz), 3, "Z"), 1.0, (x, y, 0))
        _keep(_rest(ob, TOP_Z), group, hot)
    x, y, rz = s["thermos"]
    th = kit.asset("modified_thermos", loc=(x, y, 0), rz=rz, name="bench_thermos", decimate=0.5)
    _keep(_rest(th, TOP_Z), group, hot)


# --------------------------------------------------------------------------- dressing

def _vice():
    src = _source("bench_vice_01")
    me = src.data
    bad = [i for i, m in enumerate(me.materials) if m is None]
    vice = _extract(src, lambda c: True, "bench_vice", recentre=False)
    _drop(src)
    bm = bmesh.new()
    bm.from_mesh(vice.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in bad], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    ys = [v.co.y for v in bm.verts]
    want = 0.3958  # published length of the vice (info.json, mm / 1000)
    bmesh.ops.scale(bm, vec=(want / (max(ys) - min(ys)),) * 3, verts=bm.verts)
    bm.to_mesh(vice.data)
    bm.free()
    x, y, rz = SPEC["vice"]
    _set(vice, Matrix.Rotation(R(rz), 3, "Z"), 1.0, (x, y, 0))
    # Rest it on its base. The handle hangs lower, in front of the bench edge.
    edge = max((vice.matrix_world @ v.co).x for v in vice.data.vertices)
    foot = min(p.z for p in (vice.matrix_world @ v.co for v in vice.data.vertices) if p.x < edge - 0.05)
    vice.location.z += TOP_Z - foot
    bpy.context.view_layer.update()
    return _keep(vice, "bench")


def _dressing():
    s = SPEC
    _vice()
    for key, ident, dec in (("drill", "Drill_01", 0.6), ("lube", "lubricant_spray", 0.5),
                            ("spray_cans", "spray_paint_bottles", 0.5), ("oil_can", "small_oil_can_01", 0.4),
                            ("oil_tin", "oil_tin", None)):
        x, y, rz = s[key]
        ob = kit.asset(ident, loc=(x, y, 0), rz=rz, name=f"bench_{key}", decimate=dec, group="bench")
        _keep(_rest(ob, TOP_Z), "bench")
    x, y, rz, sc = s["parts_box"]
    ob = kit.asset("cardboard_box_01", loc=(x, y, 0), rz=rz, scale=sc, name="bench_parts_box", decimate=0.4,
                   group="bench")
    _keep(_rest(ob, TOP_Z), "bench")
    for ident, x, y, rz in s["loose_tools"]:
        # lying flat: thin side down
        ob = kit.asset(ident, decimate=TOOL_POSE[ident][1], name=f"bench_loose_{ident}", group="bench")
        flat = Matrix.Identity(3) if TOOL_POSE[ident][0] == "flat_y" else Matrix.Rotation(R(90), 3, "X")
        _set(ob, Matrix.Rotation(R(rz), 3, "Z") @ flat, 1.0, (x, y, 0))
        _keep(_rest(ob, TOP_Z), "bench")
    _stack(s["side_books"], TOP_Z, "bench_side_book", "bench")
    shelf = s["shelf_z"]
    _stack(s["shelf_books"], shelf, "bench_shelf_book", "bench")
    for key, ident, dec in (("toolbox", "metal_toolbox", 0.5), ("crate", "plastic_crate_01", 0.4),
                            ("box", "cardboard_box_01", 0.4), ("crate2", "plastic_crate_01", 0.4)):
        x, y, rz = s[key]
        ob = kit.asset(ident, loc=(x, y, 0), rz=rz, name=f"bench_{key}", decimate=dec, group="bench")
        _keep(_rest(ob, shelf), "bench")


def _report():
    meshes = [o for o in _made if o.type == "MESH"]
    x0, x1, fx0, fx1, fy0, fy1 = _bench_extents()
    print(f"[bench] top x {x0:.3f}..{x1:.3f} y {B['y0']}..{B['y1']} z {TOP_Z - SPEC['top_thick']:.3f}..{TOP_Z:.3f}; "
          f"frame x {fx0:.3f}..{fx1:.3f} y {fy0:.3f}..{fy1:.3f}")
    surfaces = {"top": TOP_Z, "shelf": SPEC["shelf_z"]}
    for o in meshes:
        lo, hi = _wbounds(o)
        if o.name.startswith(("bench_tool", "bench_hook", "bench_peg", "bench_rail", "bench_leg", "bench_shelf",
                              "bench_top", "bench_foot")):
            continue
        near = min(surfaces.items(), key=lambda kv: abs(lo.z - kv[1]))
        print(f"[size] {o.name:26s} {hi.x - lo.x:.3f} x {hi.y - lo.y:.3f} x {hi.z - lo.z:.3f}  "
              f"at ({(lo.x + hi.x) / 2:.2f}, {(lo.y + hi.y) / 2:.2f})  lo.z-{near[0]} {1000 * (lo.z - near[1]):+.1f} mm  "
              f"tris {kit.tris([o])}")
    top = []
    for o in meshes:
        lo, hi = _wbounds(o)
        if abs(lo.z - TOP_Z) < 0.001 and not o.name.startswith("bench_top"):
            top.append((o, lo, hi))
    for k, (o, lo, hi) in enumerate(top):
        for o2, lo2, hi2 in top[k + 1:]:
            if lo.x < hi2.x and lo2.x < hi.x and lo.y < hi2.y and lo2.y < hi.y:
                print(f"[bench] note top bbox overlap {o.name} / {o2.name}")
    groups = {}
    for o in meshes:
        groups[o.get("group")] = groups.get(o.get("group"), 0) + kit.tris([o])
    print(f"[bench] triangles {kit.tris(meshes):,} by group {groups}")


def build():
    _made.clear()
    _materials()
    _bench()
    _pegboard()
    _tools()
    _projects()
    _writing()
    _dressing()
    _report()
    return list(_made)
