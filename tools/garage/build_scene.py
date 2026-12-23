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
import surfaces  # noqa: E402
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
    # Wall bays differ on purpose: (plaster, bare brick) per variant, see surfaces.painted_wall.
    surfaces.painted_wall("wall_a", plaster=0.25, bare=0.35, seed=1)
    surfaces.painted_wall("wall_b", plaster=0.75, bare=0.45, seed=4, split=1.35)
    surfaces.painted_wall("wall_c", plaster=0.45, bare=0.72, seed=9, split=1.25)
    surfaces.painted_wall("wall_d", plaster=0.12, bare=0.2, seed=6, split=1.02)   # mostly sound cream brick
    surfaces.painted_wall("wall_e", plaster=0.4, bare=0.25, seed=12)
    surfaces.cladding("cladding", rust=0.55, seed=2)
    surfaces.old_concrete("concrete", seed=1)
    surfaces.workshop_floor("floor", car=plan.CAR)
    surfaces.checker_plate("plate")
    kit.textured("brick", "red_brick_03", tile=1.7, tint="#c9897a", value=0.62, bump=1.0, grime=1.0, rough=1.0)
    kit.textured("roof", "corrugated_iron_02", tile=2.0, value=0.55, bump=1.0, grime=0.7, metal=0.6, rotate=0.0)
    kit.textured("steel", "rusty_painted_metal", tile=1.2, value=0.55, tint="#6b7378", bump=0.3, grime=0.6, metal=0.5)
    kit.textured("rust", "rusty_metal_02", tile=1.0, value=0.8, bump=0.4, grime=0.4, metal=0.7)
    kit.textured("plywood", "plywood", tile=1.4, value=0.8, bump=0.2, grime=0.8)
    kit.textured("osb", "oriented_strand_board", tile=1.2, value=0.75, bump=0.2, grime=0.7)
    kit.flat("blockout", "#b08a5a", rough=0.8)
    kit.flat("bulb_warm", "#ffb866", emit=40.0)
    kit.flat("pane_sun", "#fffaf0", emit=14.0)
    kit.flat("pane_dim", "#d9e4ea", emit=2.2)


SLOPE = (RIDGE - EAVE) / HW
Y0, Y1 = -ROOM["front"], D


def roof_z(x):
    return RIDGE - abs(x) * SLOPE


def shell():
    """Floor, bays of wall between concrete piers, and a roof with holes in it for the light."""
    parts = []

    def add(ob):
        parts.append(ob)
        return ob
    # Square-ish tiles, because each piece gets a square in the texture atlas. Unseen ones get fewer texels.
    ys = (Y0, -3.0, 2.0, 7.0, Y1)
    for y0, y1, weight in zip(ys, ys[1:], (0.15, 1.6, 1.2, 0.8)):
        for sx in (-1, 1):
            w = HW   # stop at the wall's inner face: outer faces are culled for the bake, so floor under the wall sees full sun
            add(box("floor", (w, y1 - y0, 0.2), loc=(sx * w / 2, (y0 + y1) / 2, -0.2), material="floor"))["texel_weight"] = weight
    # Checker-plate covers: a trench across the room, and an old pit in the bay.
    for x0, x1 in ((-4.42, -1.5), (-1.48, 1.48), (1.5, 4.42)):
        add(box("trench", (x1 - x0, 0.46, 0.006), loc=((x0 + x1) / 2, -0.55, 0.0), material="plate"))

    # Side walls: a pier at every truss, a different wall in every bay.
    trusses = sorted(plan.TRUSS_Y_FRONT + plan.TRUSS_Y)
    pw = plan.PIER["width"]
    looks = {-1: "cabdcbmac", 1: "bcbdacbmb"}   # m = sheet metal
    for sx in (-1, 1):
        edges = [Y0] + [v for y in trusses for v in (y - pw / 2, y + pw / 2)] + [Y1]
        for i in range(0, len(edges), 2):
            y0, y1 = edges[i], edges[i + 1]
            for z0, z1 in ((0, EAVE / 2), (EAVE / 2, EAVE)):
                add(box("wall_bay", (T, y1 - y0, z1 - z0), loc=(sx * (HW + T / 2), (y0 + y1) / 2, z0),
                        material="cladding" if looks[sx][i // 2] == "m" else f"wall_{looks[sx][i // 2]}"))["texel_weight"] = 1.3 if y1 > 0 else 0.15
        for y in trusses:
            add(box("pier", (T, pw - 0.012, EAVE), loc=(sx * (HW + T / 2 + 0.004), y, 0), material="concrete", bevel=0.01))
            if y in plan.PIERS_PROUD[sx]:
                d = plan.PIER["proud"]
                add(box("pier_proud", (d + 0.05, pw, plan.PIER["top"]), loc=(sx * (HW - d / 2 + 0.025), y, 0),
                        material="concrete", bevel=0.015))

    # Back wall: painted to door height, a concrete band, then cladding either side of the long window.
    wz0, wz1, wx0, wx1 = (plan.WINDOW[k] for k in ("z0", "z1", "x0", "x1"))
    yb = D + T / 2
    for x0, x1, look in ((-HW - T, -1.62, "wall_d"), (-1.62, 0.0, "cladding"), (0.0, HW + T, "wall_e")):
        add(box("wall_back", (x1 - x0, T, 2.46), loc=((x0 + x1) / 2, yb, 0), material=look))
    add(box("band", (W + 2 * T, T + 0.05, wz0 - 2.46), loc=(0, yb - 0.025, 2.46), material="concrete", bevel=0.008))
    add(box("lintel", (wx1 - wx0, T, EAVE - wz1), loc=(0, yb, wz1), material="concrete"))
    for x0, x1 in ((-HW - T, wx0), (wx1, HW + T)):
        add(box("clad_back", (x1 - x0, T, EAVE - wz0), loc=((x0 + x1) / 2, yb, wz0), material="cladding"))
    gable = [(-HW - T, EAVE), (HW + T, EAVE), (0, RIDGE + 0.1)]
    add(prism("gable_back", gable, T, loc=(0, yb, 0), material="cladding"))
    # Front, behind the camera: brick around a closed roller door.
    yf = Y0 - T / 2
    for sx in (-1, 1):
        add(box("wall_front", (1.6, T, EAVE), loc=(sx * (HW + T - 0.8), yf, 0), material="wall_b"))
    add(box("door_front", (W + 2 * T - 3.2, 0.1, 3.3), loc=(0, yf, 0), material="cladding"))
    add(box("lintel_front", (W + 2 * T - 3.2, T, EAVE - 3.3), loc=(0, yf, 3.3), material="concrete"))
    add(prism("gable_front", gable, T, loc=(0, yf, 0), material="cladding"))

    # Roof: ridge and eave strips run through; the band between them is sheet or skylight.
    th = 0.06
    sk = plan.SKYLIGHT

    def slab(sx, xa, xb, ya, yb_, name="roof"):
        prof = [(sx * xa, roof_z(xa)), (sx * xb, roof_z(xb)), (sx * xb, roof_z(xb) + th), (sx * xa, roof_z(xa) + th)]
        add(prism(name, prof, yb_ - ya, loc=(0, (ya + yb_) / 2, 0), material="roof"))

    r0, r1 = Y0 - T - 0.2, Y1 + T + 0.2
    for sx in (-1, 1):
        for ya, yb_ in ((r0, 2.0), (2.0, r1)):
            slab(sx, 0, sk["x0"], ya, yb_)
            slab(sx, sk["x1"], HW + T + 0.3, ya, yb_)
        y = r0
        for side, ya, yb_, _ in sorted(plan.SKYLIGHTS, key=lambda s: s[1]):
            if side == sx:
                slab(sx, sk["x0"], sk["x1"], y, ya)
                y = yb_
        slab(sx, sk["x0"], sk["x1"], y, r1)
    for o in parts:
        kit.tag(o, group="floor" if o.name.startswith(("floor", "trench")) else "shell")
        kit.move_to(o, "shell")
    return parts


def pane(ob):
    """Glass you see glowing, but which neither lights the room (the lamps behind it do) nor blocks the sun."""
    ob.visible_diffuse = ob.visible_shadow = ob.visible_transmission = False
    kit.tag(ob, group="emit")
    return ob


def glazing():
    """Steel glazing bars, frames and glass for the roof lights and the back window."""
    parts = []
    add = parts.append
    sk = plan.SKYLIGHT
    b = sk["bar"]
    lift = 0.02
    for side, ya, yb_, kind in plan.SKYLIGHTS:
        a = Vector((side * sk["x0"], 0, roof_z(sk["x0"]) + lift))
        c = Vector((side * sk["x1"], 0, roof_z(sk["x1"]) + lift))
        cols, rows = sk["panes"]
        for i in range(cols + 1):
            y = ya + (yb_ - ya) * i / cols
            add(beam("bar", a + Vector((0, y, 0)), c + Vector((0, y, 0)), b * (1.7 if i in (0, cols) else 1), "steel", width=b))
        for j in range(rows + 1):
            p = a.lerp(c, j / rows)
            add(box("bar", (b, yb_ - ya, b * 1.6), loc=(p.x, (ya + yb_) / 2, p.z - b * 0.8), material="steel"))
        # Upstand: the timber kerb the frame sits on, which is what catches the light around each opening.
        th = 0.1
        for x in (sk["x0"], sk["x1"]):
            add(box("kerb", (0.04, yb_ - ya, th), loc=(side * x, (ya + yb_) / 2, roof_z(x) - 0.03), material="steel"))
        glass = kit.lib.obj_from_bm("glass", _quad(a + Vector((0, ya, .02)), a + Vector((0, yb_, .02)), c + Vector((0, yb_, .02)),
                                                  c + Vector((0, ya, .02))), "pane_sun" if kind == "sun" else "pane_dim")
        pane(glass)
        if kind != "sun":
            glass.visible_shadow = True
    w = plan.WINDOW
    cols, rows = w["panes"]
    y = D + 0.12
    for i in range(cols + 1):
        x = w["x0"] + (w["x1"] - w["x0"]) * i / cols
        add(box("bar", (w["bar"] * (1.8 if i in (0, cols // 2, cols) else 1), 0.05, w["z1"] - w["z0"]), loc=(x, y, w["z0"]), material="steel"))
    for j in range(rows + 1):
        z = w["z0"] + (w["z1"] - w["z0"]) * j / rows
        add(box("bar", (w["x1"] - w["x0"], 0.05, w["bar"]), loc=(0, y, z - w["bar"] / 2), material="steel"))
    pane(kit.lib.obj_from_bm("glass_back", _quad(Vector((w["x0"], y + .04, w["z0"])), Vector((w["x1"], y + .04, w["z0"])),
                                                Vector((w["x1"], y + .04, w["z1"])), Vector((w["x0"], y + .04, w["z1"]))), "pane_sun"))
    for o in parts:
        kit.tag(o, group="structure")
    return parts


def _quad(*corners):
    import bmesh
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(c) for c in corners])
    # Face whichever way the room is.
    bm.normal_update()
    f = bm.faces[:][0] if not hasattr(bm.faces, "ensure_lookup_table") else (bm.faces.ensure_lookup_table() or bm.faces[0])
    if f.normal.dot(Vector((0, 5, 1.8)) - f.calc_center_median()) < 0:
        f.normal_flip()
    return bm


def structure():
    """Roof trusses, purlins and ridge beam."""
    parts = []
    add = parts.append
    slope = (RIDGE - EAVE) / HW
    for y in plan.TRUSS_Y_FRONT + plan.TRUSS_Y:
        # Knee braces from the pier heads out to the bottom chord.
        for sx in (-1, 1):
            add(beam("knee", (sx * (HW - 0.03), y, plan.PIER["top"] - 0.02), (sx * (HW - 0.85), y, EAVE - 0.14), 0.07, "steel", width=0.09))
        add(box("chord", (W, 0.1, 0.16), loc=(0, y, EAVE - 0.16), material="steel"))
        for sx in (-1, 1):
            add(beam("rafter", (sx * HW, y, EAVE - 0.08), (0, y, RIDGE - 0.12), 0.12, "steel", width=0.1))
            for frac_bottom, frac_top in ((0.33, 0.62), (0.7, 0.3)):
                xb, xt = sx * HW * frac_bottom, sx * HW * frac_top
                add(beam("web", (xb, y, EAVE - 0.08), (xt, y, EAVE + (HW - abs(xt)) * slope - 0.1), 0.07, "steel"))
        add(box("kingpost", (0.09, 0.09, RIDGE - EAVE - 0.05), loc=(0, y, EAVE - 0.05), material="steel"))
    for sx in (-1, 1):
        for frac in (0.22, 0.71, 0.9):   # clear of the skylights
            x = sx * HW * frac
            z = EAVE + (HW - abs(x)) * slope - 0.03
            add(box("purlin", (0.07, D + ROOM["front"], 0.12), loc=(x, (Y0 + Y1) / 2, z - 0.06), material="steel"))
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
    # The scan's shades are nearly white and read as switched off by day: darken the enamel.
    for slot in out[-1].material_slots:
        tree = slot.material.node_tree
        base = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"]
        if base.is_linked:
            src = base.links[0].from_socket
            mul = tree.nodes.new("ShaderNodeMixRGB")
            mul.blend_type = "MULTIPLY"
            mul.inputs["Fac"].default_value = 1.0
            mul.inputs["Color2"].default_value = (0.24, 0.27, 0.25, 1)
            tree.links.new(src, mul.inputs["Color1"])
            tree.links.new(mul.outputs["Color"], base)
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
        kit.spot_light(f"pendant_{i}", (x, y, z), (x, y, 0), plan.LIGHT["pendant" if y > 5 else "pendant_front"], "#ffb066", angle=150, blend=0.7,
                       radius=0.1)
        # Vented shades leak a little light upward, which is what shows the roof.
        kit.point_light(f"pendant_up_{i}", (x, y, z + 0.5), plan.LIGHT["pendant_up"], "#ffb066", radius=0.15)
        bulb = kit.sphere(f"bulb_{i}", 0.045, loc=(x, y, z + 0.02), material="bulb_warm", u=12, v=8)
        kit.tag(bulb, group="emit")
        # The lit diffuser in the mouth of the shade, which is what you actually see glowing from the floor.
        mouth = cyl(f"diffuser_{i}", 0.16, 0.05, loc=(x, y, plan.PENDANT_TOP - 1.33), material="bulb_warm", segments=20)
        kit.tag(mouth, group="emit")
    # A little warm light of its own for the books, as if from the front lamp.
    kit.spot_light("books_key", (-3.0, 0.9, 2.7), (-4.05, 1.95, 0.95), plan.LIGHT["books"], "#ffbe85", angle=46, blend=0.8, radius=0.06)
    # The sun, and the cool sky light that comes in with it through each opening.
    data = bpy.data.lights.new("sun", "SUN")
    data.energy, data.angle, data.color = plan.SUN["strength"], R(plan.SUN["angle"]), kit.srgb(plan.SUN["color"])[:3]
    sun = bpy.data.objects.new("sun", data)
    sun.rotation_euler = Vector(plan.SUN["travel"]).to_track_quat("-Z", "Y").to_euler()
    kit.collection("lights").objects.link(sun)
    sk = plan.SKYLIGHT
    tilt = math.degrees(math.atan(SLOPE))
    for i, (side, ya, yb, kind) in enumerate(plan.SKYLIGHTS):
        x = (sk["x0"] + sk["x1"]) / 2
        kit.area_light(f"sky_{i}", (side * x, (ya + yb) / 2, roof_z(x) - 0.05), (sk["x1"] - sk["x0"], yb - ya),
                       plan.LIGHT["skylight" if kind == "sun" else "dim"] * (sk["x1"] - sk["x0"]) * (yb - ya) / 4,
                       plan.LIGHT["sky_color"], rot=(0, side * tilt, 0))
    w = plan.WINDOW
    kit.area_light("sky_window", (0, D + 0.08, (w["z0"] + w["z1"]) / 2), (w["x1"] - w["x0"], w["z1"] - w["z0"]),
                   plan.LIGHT["window"], plan.LIGHT["sky_color"], rot=(-90, 0, 0))
    world = bpy.data.worlds.new("closed")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
    bpy.context.scene.world = world


def main():
    kit.reset()
    materials()
    shell()
    structure()
    glazing()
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
