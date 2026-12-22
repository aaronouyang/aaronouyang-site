"""Right wall of the garage (inner face x = +4.5), from the front opening back to the shelves.

3D printer on a steel cart (hotspot "three"), cork notice board and wall payphone (hotspot "contact"),
red tool chest on the existing tool cart, dressed shelf units, dartboard and two blank posters.

Shelf heights in SPEC were measured by ray-casting down through the plan.PROPS shelf assets:
  steel_frame_shelves_03 (x 3.78..4.42): y < 8.30 half: 0.658, 1.087, 1.753, top 2.301
                                         y > 8.33 half: 0.658 (top of the drawer unit), 1.317, top 2.301
  steel_frame_shelves_01 (x 3.96..4.44, y 9.92..10.98): 0.133, 0.639, 1.145, 1.651, top 2.130
  tool_cart top surface: 0.897 (its bounding box reaches 0.961 at the handles), y 5.07..6.18
"""
import math
import os

import bmesh
import bpy
from mathutils import Vector

import kit
import plan

R = math.radians
WALL_X = plan.ROOM["width"] / 2

SPEC = {
    # --- 3D printer hotspot
    "cart": dict(x=3.85, y=3.3, w=0.60, d=0.80, top=0.80, plate=0.02, lip=0.025, lip_t=0.012, shelf2=0.26,
                 leg=0.025, wheel_r=0.04, wheel_w=0.022, caster_h=0.12),
    "printer": dict(x=3.85, y=3.42, ext=0.02, frame_x=0.03, half_y=0.21, top=0.48,
                    bed=0.235, bed_x=-0.03, bed_top=0.1085, print_h=0.11, print_cut=0.55, infill=0.007, print_rz=-90,
                    led_w=10.0, led_color="#d6fff8", led_emit=12.0),
    "spool": dict(x=3.80, y=3.025, r=0.09, core_r=0.078, hub_r=0.03, width=0.065, rim=0.008),
    # --- contact hotspot
    "board": dict(y=2.9, z=1.75, w=1.30, h=0.95, frame=0.035, proud=0.025, cork_t=0.012),
    # (name, width, height, u, v, tilt deg, material, pin colour); u to the right (-Y), v up, from board centre
    "sheets": [
        ("sheet_note_0", 0.210, 0.297, -0.42, 0.08, -2.0, "rw_paper_white", "rw_pin_red"),
        ("sheet_note_1", 0.148, 0.210, -0.17, 0.18, 3.0, "rw_paper_white", "rw_pin_blue"),
        ("sheet_note_2", 0.127, 0.076, -0.15, -0.05, -1.5, "rw_paper_white", "rw_pin_green"),
        ("sheet_note_3", 0.180, 0.130, 0.09, -0.20, -4.0, "rw_paper_white", "rw_pin_yellow"),
        ("sheet_note_4", 0.210, 0.297, 0.38, 0.05, 1.5, "rw_paper_white", "rw_pin_red"),
        ("sheet_sticky_0", 0.076, 0.076, 0.10, 0.22, 6.0, "rw_paper_yellow", None),
        ("sheet_sticky_1", 0.076, 0.076, 0.18, 0.10, -5.0, "rw_paper_yellow2", None),
        ("sheet_sticky_2", 0.076, 0.076, -0.42, -0.30, 4.0, "rw_paper_yellow", None),
        ("sheet_sticky_3", 0.076, 0.076, -0.33, 0.24, -6.0, "rw_paper_yellow2", None, 0.003),
        ("sheet_sticky_4", 0.076, 0.076, 0.48, 0.25, 4.0, "rw_paper_yellow", None),
        ("sheet_sticky_5", 0.076, 0.076, 0.50, -0.22, -3.0, "rw_paper_yellow2", None),
        ("sheet_sticky_6", 0.076, 0.076, -0.02, 0.12, 5.0, "rw_paper_yellow", None),
        ("sheet_sticky_7", 0.076, 0.076, -0.22, 0.32, -4.0, "rw_paper_yellow", None, 0.003),
        ("sheet_kraft", 0.140, 0.100, 0.25, 0.30, 3.0, "rw_paper_kraft", "rw_pin_green"),
        ("sheet_receipt", 0.080, 0.160, 0.30, -0.30, 2.5, "rw_paper_white", "rw_pin_yellow"),
    ],
    # (column, row) in the postcard_set grid, u, v, tilt
    "postcards": [((1, 0), -0.12, -0.28, 3.0), ((2, 2), 0.10, -0.02, -2.0)],
    "clipboard": dict(y=3.76, z=1.62, paper=(0.21, 0.28)),
    "cord": dict(y=5.6, hook_z=1.95, major=0.16, minor=0.008, loops=8, stretch=1.12),
    "payphone": dict(y=4.35, z=1.45, rz=-90, decimate=0.25),
    # --- tool chest on the existing tool cart
    "chest": dict(x=3.78, y=5.47, z=0.897, rz=-90, decimate=0.5),
    "cart_tools": [  # ident, x, y, rz, rx, ry
        ("combination_wrench", 3.76, 6.10, 90, 0, 0),
        ("screwdriver", 3.66, 5.95, 5, 0, 90),
        ("pliers", 3.96, 5.97, 80, 90, 0),
    ],
    # --- shelves: ident, x, y, z (shelf surface, or "stack" = top of the previous item), rz, decimate, scale
    "shelf_jitter": 8.0,  # degrees of extra, deterministic turn per item so rows are not lined up
    "shelf_items": [
        # steel_frame_shelves_03, front half
        ("plastic_crate_01", 4.18, 7.25, 0.658, 90, 0.15, 1.0),
        ("cardboard_box_01", 4.17, 7.83, 0.658, 2, 0.12, 1.0),
        ("metal_jerrycan", 4.25, 7.22, 1.087, 90, 0.3, 1.0),
        ("metal_jerrycan_green", 4.25, 7.62, 1.087, 95, 0.3, 1.0),
        ("oil_tin", 3.98, 7.35, 1.087, 15, 0.3, 1.0),
        ("small_oil_can_01", 4.20, 8.06, 1.087, 70, 0.3, 1.0),
        ("spray_paint_bottles", 3.97, 7.92, 1.087, 80, 0.3, 1.0),
        ("crate_closed", 4.18, 7.55, 1.753, 90, 0.25, 1.0),
        ("lubricant_spray", 4.00, 8.12, 1.753, 0, 0.3, 1.0),
        ("plastic_jerrycan", 4.20, 7.30, 2.301, 90, 0.3, 1.0),
        ("cardboard_box_01", 4.15, 7.90, 2.301, 88, 0.12, 1.0),
        # steel_frame_shelves_03, back half
        ("plastic_crate_01", 4.18, 8.55, 0.658, 90, 0.15, 1.0),
        ("plastic_crate_01", 4.18, 8.56, "stack", 92, 0.15, 1.0),
        ("tire_pump", 4.30, 9.10, 0.658, 90, 0.3, 1.0),
        ("rubber_duck_toy", 3.95, 9.12, 0.658, -90, 0.3, 0.42),
        ("cardboard_box_01", 4.17, 8.62, 1.317, 0, 0.12, 1.0),
        ("plastic_crate_01", 4.18, 8.60, "stack", 88, 0.15, 1.0),
        ("plastic_jerrycan", 4.22, 9.12, 1.317, 90, 0.3, 1.0),
        ("lubricant_spray", 3.86, 9.15, 1.317, 0, 0.3, 1.0),
        ("lubricant_spray", 3.95, 9.21, 1.317, 40, 0.3, 1.0),
        ("oil_tin", 3.90, 9.00, 1.317, 0, 0.3, 1.0),
        ("metal_jerrycan_green", 4.25, 8.80, 2.301, 90, 0.3, 1.0),
        ("small_oil_can_01", 3.95, 8.88, 0.658, 84, 0.3, 1.0),
        # floor under the front half of steel_frame_shelves_03 (no bottom shelf there)
        ("metal_jerrycan", 4.25, 7.33, 0.0, 87, 0.3, 1.0),
        ("oil_tin", 4.06, 7.60, 0.0, 12, 0.3, 1.0),
        # steel_frame_shelves_01
        ("cardboard_box_01", 4.20, 10.40, 0.133, 0, 0.12, 1.0),
        ("plastic_jerrycan", 4.20, 10.15, 0.639, 0, 0.3, 1.0),
        ("plastic_crate_01", 4.20, 10.17, 1.145, 90, 0.15, 1.0),
        ("spray_paint_bottles", 4.10, 10.55, 1.145, 90, 0.3, 1.0),
        ("cardboard_box_01", 4.20, 10.30, 1.651, 0, 0.12, 1.0),
    ],
    # --- free wall at the front: dartboard and two blank posters
    "posters": [("sheet_poster_0", 0.70, 1.90), ("sheet_poster_1", 1.30, 1.90)],
    "poster_size": (0.56, 0.80),
    "dartboard": dict(y=1.85, z=1.73, rz=-90, decimate=0.5, back=0.50, back_t=0.02),
    "darts": [(0.03, 0.05), (-0.06, -0.02), (0.01, -0.09)],
}

_made = []


def _keep(ob, group, hotspot=None):
    kit.tag(ob, group=group, hotspot=hotspot)
    kit.move_to(ob, "rightwall")
    _made.append(ob)
    return ob


def _upd():
    bpy.context.view_layer.update()


def _place(ob, x, y, z=None):
    """Centre the bounding box on (x, y); rest its lowest point on z."""
    _upd()
    lo, hi = kit.lib.bounds(ob)
    ob.location.x += x - (lo.x + hi.x) / 2
    ob.location.y += y - (lo.y + hi.y) / 2
    if z is not None:
        ob.location.z += z - lo.z
    _upd()
    return ob


def _on_wall(ob, y, zc, gap=0.0):
    """Back flush against the right wall, centred on (y, zc)."""
    _upd()
    lo, hi = kit.lib.bounds(ob)
    ob.location.x += (WALL_X - gap) - hi.x
    ob.location.y += y - (lo.y + hi.y) / 2
    ob.location.z += zc - (lo.z + hi.z) / 2
    _upd()
    return ob


def _true_size(ob, ident):
    """kit.asset reads stale dimensions for files with a scaled root node (payphone came in at 1/100)."""
    import json
    info = os.path.join(kit.CACHE, "models", ident, "info.json")
    want = max(json.load(open(info))["dimensions"]) / 1000
    got = max(kit.size(ob))
    if not 0.8 < got / want < 1.25:
        ob.scale = [s * want / got for s in ob.scale]
        _upd()
    return ob


_sub_meshes = {}


def _extract(ident, key, keep, decimate=None, name=None):
    """A piece of a multi-object scan (one crate of a pair, one postcard of a set), origin at its base centre."""
    ob = kit.asset(ident, decimate=decimate, name=name)
    if key not in _sub_meshes:
        me = ob.data.copy()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median())], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        off = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)))
        for v in bm.verts:
            v.co -= off
        bm.to_mesh(me)
        bm.free()
        me.name = key
        _sub_meshes[key] = me
    ob.data = _sub_meshes[key]
    _upd()
    return ob


def _crate_closed(decimate):
    # old_military_crate is a pair: a closed crate at x < 0 and an open one with its lid at x > 0.
    return _extract("old_military_crate", "crate_closed", lambda c: c.x < 0.0, decimate, name="crate_closed")


def _postcard(col, row):
    # postcard_set_01: 4 x 5 grid in the XZ plane (facing -Y), x -0.083..0.593, z -0.272..0.273.
    x0, x1, z0, z1 = -0.083, 0.593, -0.272, 0.273
    cw, rh = (x1 - x0) / 4, (z1 - z0) / 5
    lo_x, hi_x = x0 + cw * col, x0 + cw * (col + 1)
    lo_z, hi_z = z1 - rh * (row + 1), z1 - rh * row
    return _extract("postcard_set_01", f"postcard_{col}_{row}",
                    lambda c: lo_x < c.x < hi_x and lo_z < c.z < hi_z, name=f"postcard_{col}_{row}")


# --------------------------------------------------------------------------- materials

def _materials():
    kit.painted("rw_cart_steel", "#6c7275", rough=0.45, metal=0.6, grime=0.8, chip="#3a3633", chip_amount=0.3)
    kit.flat("rw_rubber", "#1a1a1a", rough=0.8)
    kit.flat("rw_extrusion", "#1d1f22", rough=0.4, metal=0.6)
    kit.flat("rw_chrome", "#c9ccd0", rough=0.15, metal=1.0)
    kit.flat("rw_brass", "#b8913f", rough=0.3, metal=1.0)
    kit.flat("rw_motor", "#2a2a2c", rough=0.5, metal=0.4)
    kit.flat("rw_printed_dark", "#232323", rough=0.5)
    kit.flat("rw_printed_orange", "#e8641e", rough=0.4)
    kit.flat("rw_bed_alu", "#3a3d40", rough=0.35, metal=0.8)
    kit.flat("rw_pei", "#2a2622", rough=0.35, metal=0.1)
    kit.flat("rw_filament_teal", "#1fb5a8", rough=0.35)
    kit.flat("rw_cord_orange", "#d8641e", rough=0.6)
    kit.flat("rw_print_teal", "#2a9d90", rough=0.5)
    kit.flat("rw_belt", "#111111", rough=0.7)
    kit.flat("rw_backboard", "#2a1f18", rough=0.8)
    kit.flat("rw_filament_orange", "#d9661f", rough=0.35)
    kit.flat("rw_spool_black", "#151515", rough=0.4)
    kit.flat("rw_led_strip", "#e4fffb", emit=SPEC["printer"]["led_emit"], emit_color=SPEC["printer"]["led_color"])
    kit.flat("rw_printer_lcd", "#3a8dff", emit=4.0)
    kit.painted("rw_kraft_box", "#a07a4e", rough=0.9, grime=0.5, chip_amount=0.0)
    kit.textured("rw_frame_wood", "plywood", tile=0.5, tint="#a06a3c", value=0.8, bump=0.2, grime=0.5)
    kit.flat("rw_paper_white", "#e9e5da", rough=0.85)
    kit.flat("rw_paper_yellow", "#f2e27a", rough=0.8)
    kit.flat("rw_paper_yellow2", "#f7d84a", rough=0.8)
    kit.flat("rw_paper_kraft", "#c29a63", rough=0.9)
    kit.flat("rw_poster_blank", "#dcd6c9", rough=0.85)
    for name, col in (("red", "#c8282a"), ("blue", "#2a5cc8"), ("green", "#2c9a4a"), ("yellow", "#e8c020")):
        kit.flat(f"rw_pin_{name}", col, rough=0.3)
    kit.flat("rw_dart_flight", "#c42a2a", rough=0.5)
    _cork()


def _infill(spacing):
    """Cut face of the unfinished print: teal with a diagonal grid of infill walls (object space)."""
    name = "rw_print_infill"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, link = m.node_tree.nodes, m.node_tree.links.new
    bsdf = n["Principled BSDF"]
    sep = n.new("ShaderNodeSeparateXYZ")
    link(n.new("ShaderNodeTexCoord").outputs["Object"], sep.inputs[0])

    def op(kind, a, b=None, clamp=False):
        node = n.new("ShaderNodeMath")
        node.operation = kind
        node.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                node.inputs[i].default_value = v
            else:
                link(v, node.inputs[i])
        return node.outputs[0]

    lines = []
    for kind in ("ADD", "SUBTRACT"):
        d = op("FRACT", op("DIVIDE", op(kind, sep.outputs["X"], sep.outputs["Y"]), spacing))
        lines.append(op("LESS_THAN", d, 0.22))
    wall = op("MAXIMUM", *lines)
    mix = n.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = kit.srgb("#0b4c47")
    mix.inputs["Color2"].default_value = kit.srgb("#22b0a6")
    link(wall, mix.inputs["Fac"])
    link(mix.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    m.diffuse_color = kit.srgb("#1f9e96")
    return m


def _cork():
    """Warm brown cork: fine granules from Voronoi + noise, darker flecks, slight bump."""
    name = "rw_cork"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, link = m.node_tree.nodes, m.node_tree.links.new
    bsdf = n["Principled BSDF"]
    coord = n.new("ShaderNodeTexCoord")
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 400.0
    vor.inputs["Randomness"].default_value = 1.0
    link(coord.outputs["Object"], vor.inputs["Vector"])
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 160.0
    noise.inputs["Detail"].default_value = 4.0
    link(coord.outputs["Object"], noise.inputs["Vector"])
    blot = n.new("ShaderNodeTexNoise")
    blot.inputs["Scale"].default_value = 6.0
    link(coord.outputs["Object"], blot.inputs["Vector"])
    mix = n.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"
    link(vor.outputs["Distance"], mix.inputs[0])
    mix.inputs[1].default_value = 0.55
    link(noise.outputs["Fac"], mix.inputs[2])
    mix2 = n.new("ShaderNodeMath")
    mix2.operation = "MULTIPLY_ADD"
    link(blot.outputs["Fac"], mix2.inputs[0])
    mix2.inputs[1].default_value = 0.35
    link(mix.outputs[0], mix2.inputs[2])
    ramp = n.new("ShaderNodeValToRGB")
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.5, kit.srgb("#4f3519")
    el[1].position, el[1].color = 1.1, kit.srgb("#a57b4e")
    mid = el.new(0.78)
    mid.color = kit.srgb("#8a6238")
    link(mix2.outputs[0], ramp.inputs["Fac"])
    link(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.92
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.002
    link(mix.outputs[0], bump.inputs["Height"])
    link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    m.diffuse_color = kit.srgb("#a57b4e")
    return m


# --------------------------------------------------------------------------- 3D printer hotspot

def _printer_cart():
    c = SPEC["cart"]
    x, y = c["x"], c["y"]
    hw, hd = c["w"] / 2, c["d"] / 2
    parts = []
    for z_top in (c["top"], c["shelf2"]):
        parts.append(kit.box("rw_tray", (c["w"], c["d"], c["plate"]), loc=(x, y, z_top - c["plate"]),
                             material="rw_cart_steel", bevel=0.004))
        t = c["lip_t"]
        for sy in (-1, 1):
            parts.append(kit.box("rw_lip", (c["w"], t, c["lip"]), loc=(x, y + sy * (hd - t / 2), z_top),
                                 material="rw_cart_steel", bevel=0.002))
        for sx in (-1, 1):
            parts.append(kit.box("rw_lip", (t, c["d"] - 2 * t, c["lip"]), loc=(x + sx * (hw - t / 2), y, z_top),
                                 material="rw_cart_steel", bevel=0.002))
    leg = c["leg"]
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = x + sx * (hw - leg / 2), y + sy * (hd - leg / 2)
            parts.append(kit.box("rw_leg", (leg, leg, c["top"] + c["lip"] - c["caster_h"]),
                                 loc=(lx, ly, c["caster_h"]), material="rw_cart_steel", bevel=0.002))
            parts.append(kit.box("rw_caster_plate", (0.05, 0.05, 0.006), loc=(lx, ly, c["caster_h"] - 0.006),
                                 material="rw_cart_steel"))
            parts.append(kit.box("rw_caster_fork", (0.03, 0.045, 0.04), loc=(lx, ly, c["caster_h"] - 0.046),
                                 material="rw_chrome"))
            parts.append(kit.cyl("rw_wheel", c["wheel_r"], c["wheel_w"], loc=(lx, ly, c["wheel_r"]),
                                 rot=(R(90), 0, R(90)), material="rw_rubber", anchor="center", segments=16))
    # Push handle on the front (-Y) end.
    hz = c["top"] - 0.06
    for sx in (-1, 1):
        parts.append(kit.cyl("rw_handle_arm", 0.01, 0.09, loc=(x + sx * 0.22, y - hd - 0.045, hz),
                             rot=(R(90), 0, 0), material="rw_chrome", anchor="center", segments=10))
    parts.append(kit.cyl("rw_handle", 0.012, 0.46, loc=(x, y - hd - 0.09, hz), rot=(0, R(90), 0),
                         material="rw_chrome", anchor="center", segments=12))
    # Spare filament on the lower shelf.
    z2 = c["shelf2"]
    parts.append(kit.box("rw_fil_box", (0.21, 0.21, 0.075), loc=(x - 0.10, y - 0.15, z2), material="rw_kraft_box",
                         bevel=0.003))
    parts.append(kit.box("rw_fil_box", (0.21, 0.21, 0.075), loc=(x - 0.09, y - 0.14, z2 + 0.075),
                         rot=(0, 0, R(7)), material="rw_kraft_box", bevel=0.003))
    sx, sy = x + 0.08, y + 0.17
    for z0 in (z2, z2 + 0.061):
        parts.append(kit.cyl("rw_spare_flange", 0.09, 0.004, loc=(sx, sy, z0), material="rw_spool_black",
                             segments=32))
    parts.append(kit.cyl("rw_spare_fil", 0.072, 0.057, loc=(sx, sy, z2 + 0.004), material="rw_filament_orange",
                         segments=32))
    ob = kit.lib.merge(parts, "printer_cart")
    return _keep(ob, "rightwall")


def _printer():
    p = SPEC["printer"]
    c = SPEC["cart"]
    px, py, pz = p["x"], p["y"], c["top"]
    e = p["ext"]
    fx = p["frame_x"]

    def at(lx, ly, lz):
        return (px + lx, py + ly, pz + lz)

    frame, bed_parts = [], []
    add = frame.append
    # Feet and base: two rails along X, a cross rail under the gantry.
    for sx in (-1, 1):
        for sy in (-1, 1):
            add(kit.cyl("rw_foot", 0.012, 0.02, loc=at(sx * 0.19, sy * 0.13, 0), material="rw_rubber", segments=12))
    for sy in (-1, 1):
        add(kit.box("rw_base_rail", (0.42, e, e), loc=at(0, sy * 0.13, 0.02), material="rw_extrusion", bevel=0.002))
    add(kit.box("rw_cross", (e, 2 * p["half_y"] + e, e), loc=at(fx, 0, 0.04), material="rw_extrusion", bevel=0.002))
    # Uprights and top bar.
    up_h = p["top"] - e - 0.04
    for sy in (-1, 1):
        add(kit.box("rw_upright", (e, e, up_h), loc=at(fx, sy * p["half_y"], 0.04), material="rw_extrusion",
                    bevel=0.002))
    add(kit.box("rw_top_bar", (e, 2 * p["half_y"] + e, e), loc=at(fx, 0, p["top"] - e), material="rw_extrusion",
                bevel=0.002))
    # Z motors, lead screws and smooth rods.
    for sy in (-1, 1):
        add(kit.box("rw_zmotor", (0.042, 0.042, 0.042), loc=at(fx, sy * 0.175, 0.06), material="rw_motor",
                    bevel=0.002))
        add(kit.cyl("rw_leadscrew", 0.004, p["top"] - e - 0.102, loc=at(fx, sy * 0.175, 0.102), material="rw_brass",
                    segments=10))
        add(kit.cyl("rw_zrod", 0.004, p["top"] - e - 0.102, loc=at(fx + 0.012, sy * 0.19, 0.102),
                    material="rw_chrome", segments=10))
    # Bed axis: rod holders front and back, two rods along X, Y motor at the back.
    for sx in (-1, 1):
        add(kit.box("rw_rod_holder", (0.012, 0.28, 0.045), loc=at(sx * 0.20, 0, 0.04), material="rw_printed_dark",
                    bevel=0.002))
    for sy in (-1, 1):
        add(kit.cyl("rw_bed_rod", 0.004, 0.40, loc=at(0, sy * 0.06, 0.075), rot=(0, R(90), 0), material="rw_chrome",
                    anchor="center", segments=10))
    add(kit.box("rw_ymotor", (0.042, 0.042, 0.042), loc=at(0.17, 0, 0.04), material="rw_motor", bevel=0.002))
    # Y belt from the motor forward under the bed to the front holder.
    add(kit.box("rw_ybelt", (0.36, 0.006, 0.0015), loc=at(-0.01, 0, 0.066), material="rw_belt"))
    # Bed carriage (part of the bed object).
    bx = p["bed_x"]
    for sx in (-1, 1):
        for sy in (-1, 1):
            bed_parts.append(kit.box("rw_bearing", (0.03, 0.02, 0.015), loc=at(bx + sx * 0.07, sy * 0.06, 0.07),
                                     material="rw_chrome"))
            bed_parts.append(kit.cyl("rw_level_knob", 0.008, 0.012, loc=at(bx + sx * 0.1, sy * 0.1, 0.091),
                                     material="rw_printed_dark", segments=12))
    bed_parts.append(kit.box("rw_carriage", (0.22, 0.20, 0.006), loc=at(bx, 0, 0.085), material="rw_bed_alu"))
    bt = p["bed_top"]
    bed_parts.append(kit.box("rw_heatbed", (p["bed"], p["bed"], 0.004), loc=at(bx, 0, bt - 0.0055),
                             material="rw_bed_alu", bevel=0.001))
    bed_parts.append(kit.box("rw_pei", (p["bed"] - 0.004, p["bed"] - 0.004, 0.0015), loc=at(bx, 0, bt - 0.0015),
                             material="rw_pei"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            bed_parts.append(kit.box("rw_bed_clip", (0.012, 0.02, 0.009),
                                     loc=at(bx + sx * (p["bed"] / 2 - 0.003), sy * 0.075, bt - 0.0075),
                                     material="rw_belt", bevel=0.001))
    # X gantry at print height: nozzle tip touches the top of the half-finished print.
    nz = bt + p["print_h"]
    gz = nz + 0.05
    add(kit.box("rw_gantry", (e, 0.31, e), loc=at(fx, 0, gz - e / 2), material="rw_extrusion", bevel=0.002))
    for sy in (-1, 1):
        add(kit.box("rw_gantry_end", (0.05, 0.04, 0.05), loc=at(fx + 0.004, sy * 0.175, gz - 0.025),
                    material="rw_printed_dark", bevel=0.003))
    add(kit.box("rw_xmotor", (0.042, 0.042, 0.042), loc=at(fx + 0.042, 0.13, gz - 0.021), material="rw_motor",
                bevel=0.002))
    add(kit.box("rw_xbelt", (0.006, 0.30, 0.0015), loc=at(fx, 0, gz + e / 2), material="rw_belt"))
    # Print head: carriage plate, mount, body with fan, heater block and nozzle.
    hx = bx
    add(kit.box("rw_head_plate", (0.008, 0.06, 0.06), loc=at(fx - e / 2 - 0.004, 0, gz - 0.03), material="rw_bed_alu"))
    add(kit.box("rw_head_mount", (0.017, 0.04, 0.04), loc=at(hx + 0.0335, 0, nz + 0.03), material="rw_printed_dark"))
    add(kit.box("rw_head_body", (0.05, 0.05, 0.06), loc=at(hx, 0, nz + 0.018), material="rw_printed_orange",
                bevel=0.003))
    add(kit.cyl("rw_fan", 0.019, 0.006, loc=at(hx - 0.028, 0, nz + 0.048), rot=(0, R(90), 0), material="rw_motor",
                anchor="center", segments=20))
    add(kit.cyl("rw_fan_hub", 0.008, 0.008, loc=at(hx - 0.029, 0, nz + 0.048), rot=(0, R(90), 0),
                material="rw_spool_black", anchor="center", segments=12))
    add(kit.box("rw_heater", (0.02, 0.016, 0.010), loc=at(hx, 0, nz + 0.008), material="rw_chrome"))
    add(kit.cyl("rw_nozzle", 0.0008, 0.008, loc=at(hx, 0, nz), radius_top=0.004, material="rw_brass", segments=12))
    # Control box with a small glowing display, on the front.
    add(kit.box("rw_ctrl", (0.04, 0.15, 0.065), loc=at(-0.23, -0.12, 0), material="rw_motor", bevel=0.003))
    add(kit.box("rw_lcd", (0.002, 0.08, 0.035), loc=at(-0.251, -0.105, 0.017), material="rw_printer_lcd"))
    add(kit.cyl("rw_knob", 0.008, 0.01, loc=at(-0.255, -0.172, 0.033), rot=(0, R(90), 0), material="rw_chrome",
                anchor="center", segments=12))
    # LED strip under the top bar.
    add(kit.box("rw_led", (0.012, 0.30, 0.003), loc=at(fx - 0.002, 0, p["top"] - e - 0.003), material="rw_led_strip"))
    printer = _keep(kit.lib.merge(frame, "printer"), "hero_3d", "three")
    bed = _keep(kit.lib.merge(bed_parts, "printer_bed"), "hero_3d", "three")
    kit.area_light("printer_led", at(fx - 0.01, 0, p["top"] - e - 0.006), (0.015, 0.30), p["led_w"],
                   p["led_color"], rot=(0, 20, 0))
    # Half-finished print: the cat statue cut at print_cut of its height, capped, scaled to print_h.
    cat = kit.asset("concrete_cat_statue", name="printer_print")  # undecimated: decimation opens holes in the cut
    me = cat.data.copy()
    cat.data = me
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)  # the scan is split along UV seams
    h = max(v.co.z for v in bm.verts)
    zc = h * p["print_cut"]
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zc),
                           plane_no=(0, 0, 1), clear_outer=True)
    cut = [ed for ed in bm.edges if ed.is_boundary and all(abs(v.co.z - zc) < 1e-5 for v in ed.verts)]
    cap = bmesh.ops.holes_fill(bm, edges=cut, sides=0)["faces"]
    cap = bmesh.ops.triangulate(bm, faces=cap)["faces"]
    for f in bm.faces:
        f.material_index = 0
    for f in cap:
        f.material_index = 1
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(bpy.data.materials["rw_print_teal"])
    me.materials.append(_infill(p["infill"] * zc / p["print_h"]))
    cat.scale = (p["print_h"] / zc,) * 3
    cat.rotation_euler.z = R(p["print_rz"])
    _place(cat, px + hx, py, pz + bt)
    caps = [cat.matrix_world @ f.center for f in me.polygons if f.material_index == 1]
    if caps:
        area = [f.area for f in me.polygons if f.material_index == 1]
        cen = sum((c_ * a for c_, a in zip(caps, area)), Vector()) / sum(area)
        cat.location.x += px + hx - cen.x
        cat.location.y += py - cen.y
        _upd()
    _keep(cat, "hero_3d", "three")
    # Filament spool on a stand beside the printer, axle along X so it faces the room.
    s = SPEC["spool"]
    sp = []
    az = pz + 0.006 + s["r"] + 0.005
    sp.append(kit.box("rw_stand_base", (0.11, 0.06, 0.006), loc=(s["x"], s["y"], pz), material="rw_printed_dark",
                      bevel=0.002))
    for sx in (-1, 1):
        sp.append(kit.box("rw_stand_post", (0.006, 0.02, az - pz), loc=(s["x"] + sx * 0.048, s["y"],
                                                                                         pz + 0.006),
                          material="rw_printed_dark"))
    sp.append(kit.cyl("rw_axle", 0.006, 0.11, loc=(s["x"], s["y"], az), rot=(0, R(90), 0), material="rw_chrome",
                      anchor="center", segments=12))
    # Open flanges (outer rim, hub, three spokes) so the wound teal filament shows.
    for sx in (-1, 1):
        fx_ = s["x"] + sx * (s["width"] / 2 - 0.002)
        for r_in, r_out in ((s["r"] - s["rim"], s["r"]), (0.008, s["hub_r"])):
            rg = kit.ring("rw_flange", r_in, r_out, -0.002, 0.002, material="rw_spool_black", segments=40,
                          loc=(fx_, s["y"], az))
            rg.rotation_euler = (0, R(90), 0)
            sp.append(rg)
        for k in range(3):
            a = R(90 + 120 * k)
            rm = (s["hub_r"] + s["r"] - s["rim"]) / 2
            sp.append(kit.box("rw_spoke", (0.004, 0.012, s["r"] - s["rim"] - s["hub_r"] + 0.004),
                              loc=(fx_, s["y"] + rm * math.cos(a), az + rm * math.sin(a)), rot=(a - R(90), 0, 0),
                              material="rw_spool_black", anchor="center"))
    sp.append(kit.cyl("rw_filament", s["core_r"], s["width"] - 0.008, loc=(s["x"], s["y"], az), rot=(0, R(90), 0),
                      material="rw_filament_teal", anchor="center", segments=40))
    sp.append(kit.cyl("rw_spool_core", s["hub_r"], s["width"] - 0.006, loc=(s["x"], s["y"], az), rot=(0, R(90), 0),
                      material="rw_spool_black", anchor="center", segments=24))
    # Filament strand from the top of the spool up and over into the print head.
    a0 = Vector((s["x"], s["y"], az + s["core_r"]))
    a2 = Vector((px + hx, py, pz + nz + 0.078))
    a1 = Vector(((a0.x + a2.x) / 2, (a0.y + a2.y) / 2 - 0.02, pz + 0.62))
    pts = [(1 - t) ** 2 * a0 + 2 * (1 - t) * t * a1 + t ** 2 * a2 for t in (i / 16 for i in range(17))]
    for a, b_ in zip(pts, pts[1:]):
        d = b_ - a
        seg = kit.cyl("rw_strand", 0.0009, d.length, loc=a, material="rw_filament_teal", segments=6, smooth=None)
        seg.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        sp.append(seg)
    _keep(kit.lib.merge(sp, "printer_spool"), "hero_3d", "three")
    return printer, bed, cat


# --------------------------------------------------------------------------- contact hotspot

def _board_point(u, v, depth):
    b = SPEC["board"]
    return (WALL_X - b["cork_t"] - depth, b["y"] - u, b["z"] + v)


def _board():
    b = SPEC["board"]
    y, z, w, h, f, pr = b["y"], b["z"], b["w"], b["h"], b["frame"], b["proud"]
    fx = WALL_X - pr / 2
    parts = [
        kit.box("rw_frame_top", (pr, w, f), loc=(fx, y, z + h / 2 - f), material="rw_frame_wood", bevel=0.003),
        kit.box("rw_frame_bot", (pr, w, f), loc=(fx, y, z - h / 2), material="rw_frame_wood", bevel=0.003),
    ]
    for sy in (-1, 1):
        parts.append(kit.box("rw_frame_side", (pr, f, h - 2 * f), loc=(fx, y + sy * (w / 2 - f / 2), z - h / 2 + f),
                             material="rw_frame_wood", bevel=0.003))
    board = _keep(kit.lib.merge(parts, "corkboard_frame"), "hero_contact", "contact")
    cork = kit.box("corkboard", (b["cork_t"], w - 2 * f, h - 2 * f), loc=(WALL_X - b["cork_t"] / 2, y, z),
                   material="rw_cork", anchor="center")
    _keep(cork, "hero_contact", "contact")
    pins = []
    for name, sw, sh, u, v, tilt, mat, pin, *depth in SPEC["sheets"]:
        q = kit.lib.quad_uv(name, sw, sh, loc=_board_point(u, v, depth[0] if depth else 0.002),
                            rot=(0, R(tilt), R(-90)), material=mat)
        _keep(q, "hero_contact", "contact")
        q["size_m"] = [sw, sh]
        if not pin:
            continue
        # Pin near the top edge, following the tilt.
        dv = sh / 2 - 0.012
        pu, pv = u + dv * math.sin(R(tilt)), v + dv * math.cos(R(tilt))
        pins.append(kit.sphere("rw_pin", 0.0055, loc=_board_point(pu, pv, 0.006), material=pin, u=10, v=6,
                               scale=(0.8, 1, 1)))
    for (col, row), u, v, tilt in SPEC["postcards"]:
        pc = _postcard(col, row)
        pc.rotation_euler = (0, R(tilt), R(-90))
        loc = _board_point(u, v, 0.0025)
        _upd()
        lo, hi = kit.lib.bounds(pc)
        pc.location += Vector((loc[0] - hi.x, loc[1] - (lo.y + hi.y) / 2, loc[2] - (lo.z + hi.z) / 2))
        _upd()
        _keep(pc, "hero_contact", "contact")
        lo, hi = kit.lib.bounds(pc)
        pins.append(kit.sphere("rw_pin", 0.0055, loc=_board_point(u, v + (hi.z - lo.z) / 2 - 0.012, 0.0065),
                               material="rw_pin_blue", u=10, v=6, scale=(0.8, 1, 1)))
    _keep(kit.lib.merge(pins, "corkboard_pins"), "hero_contact", "contact")
    # Clipboard on a nail beside the board.
    cb = SPEC["clipboard"]
    clip = kit.asset("clipboard", rx=90, rz=-90, decimate=0.5, group="hero_contact")
    _on_wall(clip, cb["y"], cb["z"], gap=0.0)
    _keep(clip, "hero_contact", "contact")
    lo, hi = kit.lib.bounds(clip)
    nail = kit.cyl("clipboard_nail", 0.0025, 0.035, loc=(WALL_X - 0.0175, cb["y"], hi.z - 0.03), rot=(0, R(90), 0),
                   material="rw_chrome", anchor="center", segments=8)
    _keep(nail, "hero_contact", "contact")
    # A sheet under the clip: ray-cast onto the clipboard face so it sits 1 mm proud.
    pw_, ph_ = cb["paper"]
    pz_top = hi.z - 0.045
    pz_c = pz_top - ph_ / 2
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, *_ = bpy.context.scene.ray_cast(dg, Vector((WALL_X - 0.3, cb["y"], pz_c)), Vector((1, 0, 0)))
    face_x = loc.x if hit else WALL_X - 0.006
    sheet = kit.lib.quad_uv("sheet_clipboard", pw_, ph_, loc=(face_x - 0.001, cb["y"], pz_c), rot=(0, R(-0.8), R(-90)),
                            material="rw_paper_white")
    sheet["size_m"] = [pw_, ph_]
    _keep(sheet, "hero_contact", "contact")
    # Payphone.
    pp = SPEC["payphone"]
    phone = kit.asset("korean_public_payphone_01", rz=pp["rz"], decimate=pp["decimate"], name="payphone",
                      group="hero_contact")
    _true_size(phone, "korean_public_payphone_01")
    _on_wall(phone, pp["y"], pp["z"])
    _keep(phone, "hero_contact", "contact")
    return board, cork, phone


# --------------------------------------------------------------------------- chest, shelves, front wall

def _chest():
    c = SPEC["chest"]
    chest = kit.asset("metal_tool_chest", rz=c["rz"], decimate=c["decimate"], name="tool_chest")
    _place(chest, c["x"], c["y"], c["z"])
    _keep(chest, "rightwall")
    for ident, x, y, rz, rx, ry in SPEC["cart_tools"]:
        t = kit.asset(ident, rz=rz, rx=rx, ry=ry, decimate=0.5)
        _place(t, x, y, c["z"])
        _keep(t, "rightwall")


def _shelves():
    prev = None
    items = []
    for i, (ident, x, y, z, rz, dec, scale) in enumerate(SPEC["shelf_items"]):
        rz += SPEC["shelf_jitter"] * math.sin(i * 2.17 + 0.5)
        if ident == "crate_closed":
            ob = _crate_closed(dec)
            ob.rotation_euler.z = R(rz)
        else:
            ob = kit.asset(ident, rz=rz, decimate=dec, scale=scale)
        if z == "stack":
            z = kit.lib.bounds(prev)[1].z
        _place(ob, x, y, z)
        items.append(_keep(ob, "shelves"))
        prev = ob
    return items


def _front_wall():
    pw, ph = SPEC["poster_size"]
    for name, y, z in SPEC["posters"]:
        q = kit.lib.quad_uv(name, pw, ph, loc=(WALL_X - 0.003, y, z), rot=(0, 0, R(-90)), material="rw_poster_blank")
        q["size_m"] = [pw, ph]
        _keep(q, "rightwall")
    d = SPEC["dartboard"]
    board = kit.asset("dartboard", rz=d["rz"], decimate=d["decimate"])
    back = kit.box("dartboard_back", (d["back_t"], d["back"], d["back"]), loc=(WALL_X - d["back_t"] / 2, d["y"], d["z"]),
                   material="rw_backboard", anchor="center", bevel=0.004)
    _keep(back, "rightwall")
    _on_wall(board, d["y"], d["z"], gap=d["back_t"])
    _keep(board, "rightwall")
    face_x = kit.lib.bounds(board)[0].x
    darts = []
    for du, dv in SPEC["darts"]:
        y, z = d["y"] - du, d["z"] + dv
        darts.append(kit.cyl("rw_dart", 0.0028, 0.10, loc=(face_x + 0.01, y, z), rot=(0, R(-90), 0),
                             material="rw_chrome", segments=8))
        darts.append(kit.box("rw_flight", (0.03, 0.0015, 0.024), loc=(face_x - 0.09 + 0.015, y, z),
                             material="rw_dart_flight", anchor="center"))
        darts.append(kit.box("rw_flight", (0.03, 0.024, 0.0015), loc=(face_x - 0.09 + 0.015, y, z),
                             material="rw_dart_flight", anchor="center"))
    _keep(kit.lib.merge(darts, "darts"), "rightwall")


def _cord():
    """Orange extension cord coiled over a wall hook above the tool chest."""
    c = SPEC["cord"]
    hook_x = WALL_X - 0.05
    parts = [kit.cyl("rw_hook", 0.005, 0.06, loc=(WALL_X, c["y"], c["hook_z"]), rot=(0, R(-90), 0),
                     material="rw_chrome", segments=8),
             kit.cyl("rw_hook_tip", 0.005, 0.03, loc=(hook_x, c["y"], c["hook_z"]), material="rw_chrome", segments=8)]
    for i in range(c["loops"]):
        maj = c["major"] + 0.014 * math.sin(i * 1.7)
        t = kit.torus("rw_coil", maj, c["minor"], loc=(WALL_X - 0.032 - i * 0.0045, c["y"] + 0.016 * math.sin(i * 2.3),
                                                       c["hook_z"] + 0.005 + c["minor"] - maj * c["stretch"]),
                      rot=(0, R(90), R(0)), material="rw_cord_orange", major_seg=32, minor_seg=6)
        t.rotation_euler = (R(9 * math.sin(i * 1.3)), R(90), 0)
        t.scale = (c["stretch"], 1, 1)
        parts.append(t)
    lo_z = c["hook_z"] - 2 * c["major"] * c["stretch"]
    parts.append(kit.box("rw_plug", (0.03, 0.045, 0.06), loc=(WALL_X - 0.035, c["y"] - 0.06, lo_z - 0.07),
                         material="rw_cord_orange", bevel=0.004))
    parts.append(kit.cyl("rw_cord_tail", c["minor"], 0.09, loc=(WALL_X - 0.035, c["y"] - 0.06, lo_z - 0.01),
                         material="rw_cord_orange", segments=6))
    _keep(kit.lib.merge(parts, "extension_cord"), "rightwall")


def _preview_context():
    """Throwaway copies of the plan.PROPS items on this wall, only for part previews."""
    for ident, x, y, z, rz, opt in plan.PROPS:
        if x > 2.5 and not opt.get("skip"):
            ob = kit.asset(ident, loc=(x, y, z or 0.0), rz=rz, rx=opt.get("rx", 0.0), ry=opt.get("ry", 0.0))
            ob.name = f"ctx_{ident}"


def _report():
    import itertools
    print("[rightwall] sizes:")
    for ob in _made:
        if ob.type != "MESH":
            continue
        lo, hi = kit.lib.bounds(ob)
        print(f"  {ob.name:28s} size {tuple(round(v, 3) for v in hi - lo)}  min {tuple(round(v, 3) for v in lo)}"
              f"  max {tuple(round(v, 3) for v in hi)}  tris {kit.tris([ob])}")
    shelf = [o for o in _made if o.get("group") == "shelves"]
    for a, b in itertools.combinations(shelf, 2):
        (alo, ahi), (blo, bhi) = kit.lib.bounds(a), kit.lib.bounds(b)
        ov = [min(ahi[i], bhi[i]) - max(alo[i], blo[i]) for i in range(3)]
        if all(v > 0.002 for v in ov):
            print(f"  OVERLAP {a.name} / {b.name}: {[round(v, 3) for v in ov]}")


def build():
    _made.clear()
    _materials()
    _printer_cart()
    _printer()
    _board()
    _chest()
    _shelves()
    _front_wall()
    _cord()
    if os.environ.get("GARAGE_PREVIEW") == "1":
        _preview_context()
        _report()
    meshes = [o for o in _made if o.type == "MESH"]
    print(f"[rightwall] {len(_made)} objects, {kit.tris(meshes):,} triangles")
    return list(_made)
