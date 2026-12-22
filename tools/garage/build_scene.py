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
    kit.textured("brick", "red_brick_03", tile=1.7, tint="#c9897a", value=0.62, bump=1.0, grime=1.0, rough=1.0)
    kit.textured("floor", "concrete_floor_worn_001", tile=3.2, tint="#b5b0a8", value=0.62, bump=0.35, grime=0.55,
                 rough=0.9, puddles=0.18)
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
    have = lambda part: os.path.exists(os.path.join(kit.HERE, "props", f"{part}.py"))  # noqa: E731
    for ident, x, y, z, rz, opt in plan.PROPS:
        if opt.get("skip") or (opt.get("unless") and have(opt["unless"])):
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
        # The scan hangs from its origin; lift it so the top of its cord meets the roof.
        lo, hi = kit.lib.bounds(lamp)
        lamp.location.z += plan.PENDANT_TOP - hi.z
        bpy.context.view_layer.update()
        out.append(lamp)
    return out


# Parts built in code, one module each under props/. Until a module exists its grey stand-in is used.
PARTS = {
    "car": [],
    "bench": ["bo_bench", "bo_pegboard"],
    "desk": ["bo_tvs", "bo_tripod"],
    "rightwall": ["bo_printer_cart", "bo_printer", "bo_corkboard"],
    "fixtures": ["bo_worklight", "bo_hoist", "bo_neon"],
}


def custom_parts(only=None):
    only = only or (str(kit.arg("parts")).split(",") if kit.arg("parts") else None)
    """Run each part module's build(); returns the names of stand-ins that are now replaced."""
    import importlib
    replaced = []
    for part, stand_ins in PARTS.items():
        if only is not None and part not in only:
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


def sheets():
    """Put artwork on the printed sheets and hand-letter the notes."""
    for name, file in plan.SHEET_IMAGES.items():
        ob = bpy.data.objects.get(name)
        path = os.path.join(kit.HERE, "textures", file)
        if not ob or not os.path.exists(path):
            continue
        m = bpy.data.materials.new(f"{name}_print")
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        tex = m.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(path, check_existing=True)
        m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.62
        ob.data.materials.clear()
        ob.data.materials.append(m)
        ob["texel_weight"] = 14.0 if "blueprint" in name else 5.0

    font = bpy.data.fonts.load(os.path.join(kit.HERE, "fonts", "Caveat.ttf"))
    ink = kit.flat("note_ink", "#1c2233", rough=0.7)
    for name, lines in plan.SHEET_NOTES.items():
        ob = bpy.data.objects.get(name)
        if not ob:
            continue
        w, h = kit.size(ob).y, kit.size(ob).z   # these sheets hang on the right wall, facing -X
        cu = bpy.data.curves.new(f"{name}_text", "FONT")
        cu.body = "\n".join(lines)
        cu.font = font
        cu.align_x = "LEFT"
        cu.space_line = 0.95
        cu.resolution_u = 2
        tmp = bpy.data.objects.new(f"{name}_tmp", cu)
        bpy.context.scene.collection.objects.link(tmp)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(tmp)
        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        scale = min(w * 0.8 / (max(xs) - min(xs)), h * 0.72 / (max(ys) - min(ys)))
        # Text is written in XY facing +Z; the sheet quad lies in its local XZ plane facing -Y.
        to_sheet = Matrix(((1, 0, 0, 0), (0, 0, -1, -0.0008), (0, 1, 0, 0), (0, 0, 0, 1)))
        centre = Matrix.Translation((-(max(xs) + min(xs)) / 2 * scale, -(max(ys) + min(ys)) / 2 * scale, 0))
        me.transform(ob.matrix_world @ to_sheet @ centre @ Matrix.Scale(scale, 4))
        me.materials.append(ink)
        text = bpy.data.objects.new(f"{name}_ink", me)
        bpy.context.scene.collection.objects.link(text)
        kit.tag(text, group=ob.get("group", "props"), hotspot=ob.get("hotspot"))


def lights():
    """Room lighting. Lights that belong to a part (work light, neon, screens, desk lamp) are made by that part."""
    for i, (x, y) in enumerate(plan.PENDANTS):
        z = plan.PENDANT_TOP - 1.2   # just inside the shade
        kit.spot_light(f"pendant_{i}", (x, y, z), (x, y, 0), plan.LIGHT["pendant"], "#ffbe85", angle=150, blend=0.7,
                       radius=0.1)
        # Vented shades leak a little light upward, which is what shows the roof.
        kit.point_light(f"pendant_up_{i}", (x, y, z + 0.5), plan.LIGHT["pendant_up"], "#ffbe85", radius=0.15)
        bulb = kit.sphere(f"bulb_{i}", 0.045, loc=(x, y, z + 0.02), material="bulb_warm", u=12, v=8)
        kit.tag(bulb, group="emit")
        # The lit diffuser in the mouth of the shade, which is what you actually see glowing from the floor.
        mouth = cyl(f"diffuser_{i}", 0.16, 0.012, loc=(x, y, plan.PENDANT_TOP - 1.31), material="bulb_warm", segments=20)
        kit.tag(mouth, group="emit")
    # Cool light from a street lamp outside: it lights the apron and only the first metre or two of floor.
    kit.spot_light("street", (-3.0, -10.0, 7.0), (0.6, -1.2, 0.0), plan.LIGHT["street"], "#a9c8ff", angle=66, blend=0.6,
                   radius=0.4)
    world = bpy.data.worlds.new("night")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.012, 0.02, 0.035, 1)
    bg.inputs["Strength"].default_value = plan.LIGHT["sky"]
    bpy.context.scene.world = world


def main():
    kit.reset()
    materials()
    shell()
    structure()
    placed = props()
    blockout_customs(skip=custom_parts())
    sheets()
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
