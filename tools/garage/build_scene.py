"""Builds the garage scene and saves tools/garage/work/garage.blend.

    Blender -b --factory-startup -P tools/garage/build_scene.py -- [--clay] [--render hero,top] [--samples 64]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import kit  # noqa: E402
import plan  # noqa: E402
from kit import R, box, cyl, prism  # noqa: E402

ROOM = plan.ROOM
W, D = ROOM["width"], ROOM["depth"]
HW = W / 2
EAVE, RIDGE, T = ROOM["eave"], ROOM["ridge"], ROOM["wall"]


def beam(name, a, b, thick, material, width=None):
    """Rectangular bar between two points."""
    a, b = Vector(a), Vector(b)
    d = b - a
    ob = box(name, (width or thick, thick, d.length), material=material, anchor="center")
    ob.matrix_world = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bpy.context.view_layer.update()
    return ob


def materials():
    kit.textured("brick", "painted_worn_brick", tile=2.2, value=0.85, bump=0.8, grime=1.0)
    kit.textured("floor", "garage_floor", tile=3.0, value=0.8, bump=0.3, grime=0.6, rough=0.85)
    kit.textured("apron", "asphalt_02", tile=3.0, value=0.7, bump=0.5, grime=0.3)
    kit.textured("concrete", "concrete_wall_006", tile=2.5, value=0.8, bump=0.5, grime=1.0)
    kit.textured("roof", "corrugated_iron_02", tile=2.0, value=0.55, bump=1.0, grime=0.7, metal=0.6, rotate=0.0)
    kit.textured("steel", "rusty_painted_metal", tile=1.2, value=0.55, tint="#6b7378", bump=0.3, grime=0.6, metal=0.5)
    kit.textured("rust", "rusty_metal_02", tile=1.0, value=0.8, bump=0.4, grime=0.4, metal=0.7)
    kit.textured("plywood", "plywood", tile=1.4, value=0.8, bump=0.2, grime=0.8)
    kit.textured("osb", "oriented_strand_board", tile=1.2, value=0.75, bump=0.2, grime=0.7)
    kit.flat("blockout", "#b08a5a", rough=0.8)
    kit.flat("bulb_warm", "#ffb866", emit=40.0)


def shell():
    parts = []
    add = parts.append
    apron = ROOM["apron"]
    add(box("floor", (W + 2 * T, D, 0.2), loc=(0, D / 2, -0.2), material="floor"))
    add(box("apron", (W + 8, apron, 0.2), loc=(0, -apron / 2, -0.2), material="apron"))
    for sx in (-1, 1):
        add(box("wall_side", (T, D, EAVE), loc=(sx * (HW + T / 2), D / 2, 0), material="brick"))
    add(box("wall_back", (W + 2 * T, T, EAVE), loc=(0, D + T / 2, 0), material="brick"))
    gable = [(-HW - T, EAVE), (HW + T, EAVE), (0, RIDGE + 0.1)]
    add(prism("gable_back", gable, T, loc=(0, D + T / 2, 0), material="brick"))
    # Front: concrete pillars and lintel framing the opening, brick gable above.
    op = ROOM["opening"]
    for sx in (-1, 1):
        add(box("pillar", (0.55, 0.5, EAVE), loc=(sx * (HW + 0.05), -0.25, 0), material="concrete", bevel=0.02))
    add(box("lintel", (W + 1.2, 0.5, EAVE - op), loc=(0, -0.25, op), material="concrete", bevel=0.02))
    add(prism("gable_front", gable, 0.4, loc=(0, -0.2, 0), material="concrete"))
    add(box("shutter_housing", (W - 0.5, 0.42, 0.4), loc=(0, 0.25, op - 0.02), material="steel"))
    # Roof: two corrugated slopes.
    th = 0.06
    for sx in (-1, 1):
        prof = [(0, RIDGE), (sx * (HW + T + 0.3), EAVE - 0.05), (sx * (HW + T + 0.3), EAVE - 0.05 + th), (0, RIDGE + th)]
        add(prism("roof", prof, D + 1.0, loc=(0, D / 2, 0), material="roof"))
    for o in parts:
        kit.tag(o, group="shell")
        kit.move_to(o, "shell")
    return parts


def structure():
    """Roof trusses, purlins and ridge beam."""
    parts = []
    add = parts.append
    slope = (RIDGE - EAVE) / HW
    for y in plan.TRUSS_Y:
        add(box("chord", (W, 0.1, 0.16), loc=(0, y, EAVE - 0.16), material="steel"))
        for sx in (-1, 1):
            add(beam("rafter", (sx * HW, y, EAVE - 0.08), (0, y, RIDGE - 0.12), 0.12, "steel", width=0.1))
            for frac_bottom, frac_top in ((0.33, 0.62), (0.7, 0.3)):
                xb, xt = sx * HW * frac_bottom, sx * HW * frac_top
                add(beam("web", (xb, y, EAVE - 0.08), (xt, y, EAVE + (HW - abs(xt)) * slope - 0.1), 0.07, "steel"))
        add(box("kingpost", (0.09, 0.09, RIDGE - EAVE - 0.05), loc=(0, y, EAVE - 0.05), material="steel"))
    for sx in (-1, 1):
        for frac in (0.2, 0.5, 0.8):
            x = sx * HW * frac
            z = EAVE + (HW - abs(x)) * slope - 0.03
            add(box("purlin", (0.07, D, 0.12), loc=(x, D / 2, z - 0.06), material="steel"))
    for o in parts:
        kit.tag(o, group="structure")
        kit.move_to(o, "shell")
    return parts


def props():
    out = []
    for ident, x, y, z, rz, opt in plan.PROPS:
        if opt.get("skip"):
            continue
        ob = kit.asset(ident, loc=(x, y, z or 0.0), rz=rz, rx=opt.get("rx", 0.0), ry=opt.get("ry", 0.0),
                       group=opt.get("group", "props"), decimate=opt.get("decimate"))
        if opt.get("hotspot"):
            ob["hotspot"] = opt["hotspot"]
        if z in (None, 0.0) and "rx" in opt:
            kit.rest_on(ob, 0.0)
        out.append(ob)
    for x, y in plan.PENDANTS:
        lamp = kit.asset("hanging_industrial_lamp", loc=(x, y, 0), group="lamps")
        lamp.location.z = RIDGE - 0.75 - kit.size(lamp).z
        out.append(lamp)
    return out


# Parts built in code, one module each under props/. Until a module exists its grey stand-in is used.
PARTS = {
    "bench": ["bo_bench", "bo_pegboard"],
    "desk": ["bo_tvs", "bo_tripod"],
    "rightwall": ["bo_printer_cart", "bo_printer", "bo_corkboard"],
    "fixtures": ["bo_worklight", "bo_hoist", "bo_neon"],
}


def custom_parts(only=None):
    """Run each part module's build(); returns the names of stand-ins that are now replaced."""
    import importlib
    replaced = []
    for part, stand_ins in PARTS.items():
        if only and part not in only:
            continue
        if not os.path.exists(os.path.join(kit.HERE, "props", f"{part}.py")):
            continue
        mod = importlib.import_module(f"props.{part}")
        objs = mod.build() or []
        print(f"[part] {part}: {len(objs)} objects, {kit.tris([o for o in objs if o.type == 'MESH']):,} triangles")
        replaced += stand_ins
    return replaced


def blockout_customs(skip=()):
    """Stand-ins for the parts that get built in code. Sizes are the real ones."""
    b = plan.BENCH
    out = [
        box("bo_bench", (b["depth"], b["y1"] - b["y0"], b["height"]), loc=(b["x"], (b["y0"] + b["y1"]) / 2, 0),
            material="blockout"),
        box("bo_pegboard", (0.03, plan.PEGBOARD["y1"] - plan.PEGBOARD["y0"], plan.PEGBOARD["z1"] - plan.PEGBOARD["z0"]),
            loc=(-HW + 0.03, (plan.PEGBOARD["y0"] + plan.PEGBOARD["y1"]) / 2, plan.PEGBOARD["z0"]), material="blockout"),
        box("bo_worklight", (0.5, 0.5, 1.75), loc=(-0.15, 5.2, 0), material="blockout"),
        box("bo_printer_cart", (0.6, 0.8, 0.8), loc=(3.85, 3.3, 0), material="blockout"),
        box("bo_printer", (0.44, 0.44, 0.5), loc=(3.85, 3.3, 0.8), material="blockout"),
        box("bo_corkboard", (0.04, 1.3, 0.95), loc=(HW - 0.03, 3.3, 1.45), material="blockout"),
        box("bo_tvs", (0.6, 0.9, 0.9), loc=(-3.3, 11.25, 0.79), material="blockout"),
        box("bo_tripod", (0.3, 0.3, 1.4), loc=(-1.75, 10.4, 0), material="blockout"),
        box("bo_hoist", (0.25, 0.25, 1.9), loc=(0.6, 7.6, 2.75), material="blockout"),
        box("bo_neon", (1.5, 0.05, 0.5), loc=(3.0, D - 0.04, 2.55), material="blockout"),
    ]
    for o in out:
        if o.name in skip:
            bpy.data.objects.remove(o)
        else:
            kit.tag(o, group="blockout")
    return out


def lights():
    for i, (x, y) in enumerate(plan.PENDANTS):
        kit.spot_light(f"pendant_{i}", (x, y, RIDGE - 0.75 - 1.2), (x, y, 0), 900, "#ffb066", angle=150, blend=0.6,
                       radius=0.12)
    kit.spot_light("worklight", (-0.15, 5.2, 1.7), (1.3, 6.4, 0.6), 500, "#ffe0b0", angle=70, blend=0.5, radius=0.1)
    kit.area_light("tv_glow", (-3.05, 10.9, 1.25), (0.8, 0.7), 60, "#58d6d0", rot=(90, 0, 180))
    kit.area_light("neon", (3.0, D - 0.15, 2.8), (1.4, 0.4), 40, "#39e6d2", rot=(90, 0, 180))
    kit.spot_light("desklamp", (-3.75, 4.1, 1.55), (-3.95, 3.3, 0.92), 60, "#ffc98a", angle=80, blend=0.5, radius=0.04)
    # Cool light from the street outside.
    kit.area_light("street", (-3.0, -7.0, 5.5), (5, 5), 2600, "#7fa6d8", rot=(55, 0, -20))
    world = bpy.data.worlds.new("night")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.012, 0.02, 0.035, 1)
    bg.inputs["Strength"].default_value = 1.0
    bpy.context.scene.world = world


def main():
    kit.reset()
    materials()
    shell()
    structure()
    placed = props()
    blockout_customs(skip=custom_parts())
    lights()
    for name, (pos, target, lens) in plan.CAMERAS.items():
        # The plan view looks down through the roof, so it clips everything above the eaves.
        kit.camera(f"cam_{name}", pos, target, lens, clip_start=pos[2] - EAVE + 0.3 if name == "top" else 0.05)
    print(f"[scene] {len(placed)} props, {kit.tris():,} triangles")
    if kit.arg("report"):
        for o in placed:
            lo, hi = kit.lib.bounds(o)
            print(f"[prop] {o.name:30s} x {lo.x:6.2f}..{hi.x:6.2f}  y {lo.y:6.2f}..{hi.y:6.2f}  z {lo.z:5.2f}..{hi.z:5.2f}  tris {kit.tris([o]):7d}")
    kit.save()

    views = kit.arg("render")
    if views:
        kit.setup_cycles(samples=int(kit.arg("samples", 64)), exposure=float(kit.arg("exposure", 0.0)))
        kit.clay_override(bool(kit.arg("clay")))
        suffix = "_clay" if kit.arg("clay") else ""
        for view in str(views).split(","):
            res = (900, 900) if view == "top" else None
            kit.render(f"{view}{suffix}", f"cam_{view}", res=res)


if __name__ == "__main__":
    main()
