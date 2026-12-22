"""Shared helpers for the drive-world asset scripts.

Run the build scripts headless so they never touch an open Blender session:
    Blender -b --factory-startup -P tools/blender/build_car.py
"""
import math
import os

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PREVIEW_DIR = os.path.join(HERE, "out")
# Raw exports land here; build.sh compresses them into public/drive.
OUT_DIR = os.path.join(PREVIEW_DIR, "raw")
FONT_PATH = os.path.join(HERE, "fonts", "BodoniModa.ttf")


def srgb(hex_color, alpha=1.0):
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, alpha)


# Material slots. The runtime swaps each of these for a tuned three.js material
# by name, so the values here only need to carry intent and preview well.
MATS = {
    # car
    "paint": dict(color="#ecebe4", rough=0.35),
    "trim": dict(color="#1a1b18", rough=0.6),
    "interior": dict(color="#20221d", rough=0.9),
    "seat": dict(color="#8d9163", rough=0.8),
    "glass": dict(color="#aab6b0", rough=0.1, alpha=0.35),
    "chrome": dict(color="#c9cbc4", rough=0.2, metal=1.0),
    "tire": dict(color="#121311", rough=0.95),
    "rim": dict(color="#b9bbb2", rough=0.35, metal=0.9),
    "headlight": dict(color="#fff3d6", emit=4.0),
    "taillight": dict(color="#ff2a1c", emit=3.0),
    # world
    "ground": dict(color="#1c1f19", rough=1.0),
    "road": dict(color="#272a24", rough=0.95),
    "road_line": dict(color="#d8d6cc", rough=0.9),
    "pad": dict(color="#2f322b", rough=0.9),
    "plaster": dict(color="#e2dfd4", rough=0.9),
    "plaster_dark": dict(color="#3a3d34", rough=0.9),
    "olive": dict(color="#8d9163", rough=0.85),
    "wood": dict(color="#7d6a4f", rough=0.85),
    "metal": dict(color="#23251f", rough=0.6, metal=0.4),
    "scaffold": dict(color="#2a2c26", rough=0.7),
    "paper": dict(color="#efece2", rough=0.95),
    "foliage": dict(color="#2f3a28", rough=1.0),
    "foliage_light": dict(color="#46533a", rough=1.0),
    "trunk": dict(color="#3b3227", rough=1.0),
    "glass_lit": dict(color="#ffd9a3", emit=3.0),
    "sign": dict(color="#f0eee8", emit=2.0),
    "sign_side": dict(color="#8a8b82", rough=0.9),
    "accent_glow": dict(color="#c6c99f", emit=2.5),
    "screen": dict(color="#dfe3d6", emit=1.5),
    "poster": dict(color="#dfe3d6", emit=1.2),
    "beam": dict(color="#ffe9c4", emit=0.6, alpha=0.2),
}


def mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    spec = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    col = srgb(spec["color"], spec.get("alpha", 1.0))
    m.diffuse_color = col
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = spec.get("rough", 0.8)
    bsdf.inputs["Metallic"].default_value = spec.get("metal", 0.0)
    if "alpha" in spec:
        bsdf.inputs["Alpha"].default_value = spec["alpha"]
    if "emit" in spec:
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = spec["emit"]
    return m


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    return scene


def _link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def obj_from_bm(name, bm, material=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=None):
    """Turn a bmesh into a linked object. `smooth` is an auto-smooth angle in degrees."""
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    if material:
        me.materials.append(mat(material))
    if smooth is not None:
        shade_smooth(me, smooth)
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = Euler(rot)
    _link(ob)
    bpy.context.view_layer.update()
    return ob


def shade_smooth(me, angle_deg=40):
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(angle_deg))


def box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), material="plaster", bevel=0.0,
        anchor="bottom", bevel_segments=1):
    """Axis-aligned box. anchor='bottom' sits on loc, 'center' is centred on loc."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if anchor == "bottom":
        bmesh.ops.translate(bm, vec=(0, 0, sz / 2), verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=bevel_segments,
                        affect="EDGES", profile=0.5)
    return obj_from_bm(name, bm, material, loc, rot,
                       smooth=40 if bevel_segments > 1 else None)


def cyl(name, radius, height, loc=(0, 0, 0), rot=(0, 0, 0), material="plaster",
        segments=20, radius_top=None, bevel=0.0, smooth=50, anchor="bottom"):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments,
                          radius1=radius, radius2=radius if radius_top is None else radius_top,
                          depth=height)
    if anchor == "bottom":
        bmesh.ops.translate(bm, vec=(0, 0, height / 2), verts=bm.verts)
    if bevel > 0:
        rim = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6]
        bmesh.ops.bevel(bm, geom=rim, offset=bevel, segments=2, affect="EDGES", profile=0.5)
    return obj_from_bm(name, bm, material, loc, rot, smooth=smooth)


def sphere(name, radius, loc=(0, 0, 0), scale=(1, 1, 1), material="plaster", u=16, v=10,
           rot=(0, 0, 0), smooth=60):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=radius)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return obj_from_bm(name, bm, material, loc, rot, smooth=smooth)


def ico(name, radius, loc=(0, 0, 0), material="plaster", subdiv=1, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    return obj_from_bm(name, bm, material, loc, rot)


def torus(name, major, minor, loc=(0, 0, 0), rot=(0, 0, 0), material="trim",
          major_seg=24, minor_seg=8, arc=math.tau):
    """Torus (or arc of one) in the XY plane, centred on loc."""
    bm = bmesh.new()
    closed = abs(arc - math.tau) < 1e-6
    n = major_seg if closed else major_seg + 1
    rings = []
    for i in range(n):
        a = arc * i / major_seg
        ring = []
        for j in range(minor_seg):
            b = math.tau * j / minor_seg
            r = major + minor * math.cos(b)
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), minor * math.sin(b))))
        rings.append(ring)
    last = n if closed else n - 1
    for i in range(last):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(minor_seg):
            k = (j + 1) % minor_seg
            bm.faces.new((a[j], b[j], b[k], a[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, material, loc, rot, smooth=60)


def prism(name, profile, depth, loc=(0, 0, 0), rot=(0, 0, 0), material="plaster",
          bevel=0.0):
    """Extrude a 2D profile [(x, z), ...] along +Y by `depth`, centred in Y."""
    bm = bmesh.new()
    front = [bm.verts.new((x, -depth / 2, z)) for x, z in profile]
    back = [bm.verts.new((x, depth / 2, z)) for x, z in profile]
    n = len(profile)
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[j], front[i], back[i], back[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1,
                        affect="EDGES", profile=0.5)
    return obj_from_bm(name, bm, material, loc, rot)


def ring(name, r_in, r_out, z0, z1, material="plaster", segments=48, loc=(0, 0, 0),
         start=0.0, arc=math.tau):
    """Solid annulus (or arc of one) between two heights."""
    bm = bmesh.new()
    closed = abs(arc - math.tau) < 1e-6
    n = segments if closed else segments + 1
    cols = []
    for i in range(n):
        a = start + arc * i / segments
        c, s = math.cos(a), math.sin(a)
        cols.append((bm.verts.new((r_in * c, r_in * s, z0)), bm.verts.new((r_out * c, r_out * s, z0)),
                     bm.verts.new((r_out * c, r_out * s, z1)), bm.verts.new((r_in * c, r_in * s, z1))))
    last = n if closed else n - 1
    for i in range(last):
        a, b = cols[i], cols[(i + 1) % n]
        for k in range(4):
            m = (k + 1) % 4
            bm.faces.new((a[k], b[k], b[m], a[m]))
    if not closed:
        bm.faces.new(cols[0])
        bm.faces.new(list(reversed(cols[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(name, bm, material, loc, smooth=50)


def flat_poly(name, pts, z, material="road", loc=(0, 0, 0), rot=(0, 0, 0)):
    """Single upward-facing polygon from XY points."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in pts])
    if f.normal.z < 0:
        f.normal_flip()
    bm.normal_update()
    if bm.faces[:][0].normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return obj_from_bm(name, bm, material, loc, rot)


def quad_uv(name, width, height, loc=(0, 0, 0), rot=(0, 0, 0), material="screen"):
    """Upright quad in the XZ plane facing -Y, with 0..1 UVs."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    w, h = width / 2, height / 2
    pts = [(-w, 0, -h, 0, 0), (w, 0, -h, 1, 0), (w, 0, h, 1, 1), (-w, 0, h, 0, 1)]
    verts = [bm.verts.new(p[:3]) for p in pts]
    f = bm.faces.new(verts)
    for loop, p in zip(f.loops, pts):
        loop[uv].uv = (p[3], p[4])
    return obj_from_bm(name, bm, material, loc, rot)


_font = None


def text(name, body, size, depth, loc=(0, 0, 0), rot=(0, 0, 0), face="sign",
         side="sign_side", align="LEFT", spacing=1.0, resolution=3):
    """Extruded Bodoni lettering standing upright, reading from -Y, baseline at loc."""
    global _font
    if _font is None:
        _font = bpy.data.fonts.load(FONT_PATH)
    cu = bpy.data.curves.new(name + "_cu", "FONT")
    cu.body = body
    cu.font = _font
    cu.size = size
    cu.extrude = depth / 2
    cu.resolution_u = resolution
    cu.align_x = align
    cu.space_character = spacing
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    _link(tmp)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)

    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.5), verts=bm.verts, edges=bm.edges)
    # Text is built in XY facing +Z; stand it up so it reads from -Y.
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"),
                     verts=bm.verts)
    bm.normal_update()
    for f in bm.faces:
        f.material_index = 0 if abs(f.normal.y) > 0.9 else 1
    ob = obj_from_bm(name, bm, None, loc, rot)
    ob.data.materials.append(mat(face))
    ob.data.materials.append(mat(side))
    return ob


def bounds(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), props=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.5
    e.location = loc
    e.rotation_euler = Euler(rot)
    e.scale = scale
    for k, v in (props or {}).items():
        e[k] = v
    _link(e)
    bpy.context.view_layer.update()
    return e


def evaluated_mesh(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(ob.evaluated_get(dg))


def apply_modifiers(ob):
    me = evaluated_mesh(ob)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


def transform(objs, matrix):
    for o in objs:
        o.matrix_world = matrix @ o.matrix_world
    bpy.context.view_layer.update()


def merge(objs, name, keep_uv=False):
    """Bake world transforms and join objects into one mesh, one slot per material."""
    bpy.context.view_layer.update()
    bm = bmesh.new()
    if keep_uv:
        bm.loops.layers.uv.new("UVMap")
    slots = []
    for o in objs:
        remap = []
        for s in o.material_slots:
            if s.material.name not in slots:
                slots.append(s.material.name)
            remap.append(slots.index(s.material.name))
        v0, f0 = len(bm.verts), len(bm.faces)
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bmesh.ops.transform(bm, matrix=o.matrix_world, verts=bm.verts[v0:])
        for f in bm.faces[f0:]:
            f.material_index = remap[f.material_index] if remap else 0
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for s in slots:
        me.materials.append(mat(s))
    for o in objs:
        data = o.data
        bpy.data.objects.remove(o)
        if data.users == 0:
            bpy.data.meshes.remove(data)
    out = bpy.data.objects.new(name, me)
    _link(out)
    bpy.context.view_layer.update()
    return out


def tri_count(objs=None):
    objs = objs or [o for o in bpy.context.scene.objects if o.type == "MESH"]
    return sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons)


def export_glb(filename, objs=None):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)
    for o in bpy.context.scene.objects:
        o.select_set(objs is None or o in objs)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_apply=True,
        export_yup=True, export_extras=True, export_cameras=False, export_lights=False,
        export_animations=False, export_tangents=False, export_materials="EXPORT",
    )
    print(f"[export] {path} {os.path.getsize(path) / 1024:.1f} KB, {tri_count()} tris")
    return path


def render_previews(prefix, views, size=(1100, 700), lens=50, dark=False):
    """Workbench renders for a quick geometry read. views: {name: (cam_xyz, target_xyz)}."""
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.film_transparent = False
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_cavity = True
    sh.show_shadows = True
    sh.show_object_outline = False
    scene.display.render_aa = "8"
    world = bpy.data.worlds.new("preview")
    world.color = (0.02, 0.022, 0.02) if dark else (0.35, 0.36, 0.34)
    scene.world = world
    cam_data = bpy.data.cameras.new("preview_cam")
    cam_data.lens = lens
    cam_data.clip_end = 2000
    cam = bpy.data.objects.new("preview_cam", cam_data)
    _link(cam)
    scene.camera = cam
    for name, (pos, target) in views.items():
        cam.location = pos
        direction = Vector(target) - Vector(pos)
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(PREVIEW_DIR, f"{prefix}_{name}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
