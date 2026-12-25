"""Bakes tools/garage/work/garage.blend into web assets.

    Blender -b --factory-startup -P tools/garage/bake.py -- [--groups shell,car] [--scale 0.5] [--samples 128]

For every bake group (the `group` tag on objects) this writes three textures that share one
UV atlas: colour, ORM (G = roughness, B = metalness) and light (path-traced diffuse light,
encoded as sRGB of sqrt(value / LIGHT_RANGE); the site squares it back) and, for surfaces with relief, a normal map. Geometry goes to work/out/garage.glb with one
material per group and no embedded textures; the site loads the textures by group name.
"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import kit  # noqa: E402

OUT = os.path.join(kit.WORK, "out")
LIGHT_RANGE = 14.0  # brightest light value the 8-bit lightmap can hold

# Object groups are merged into a handful of atlases. Anything unlisted lands in "props".
ATLAS = {
    "shell": "shell", "floor": "floor", "shell_decals": "floor",
    "structure": "structure", "services": "structure", "fixtures": "structure", "neon": "structure",
    "bench": "left", "desk": "left",
    "rightwall": "right", "shelves": "right",
    "car": "car",
    "hero_projects": "hero_projects", "hero_writing": "hero_writing", "hero_videos": "hero_videos",
    "hero_3d": "hero_3d", "hero_contact": "hero_contact",
}
# Texture sizes per atlas: (colour, orm, light). Anything unlisted uses DEFAULT.
SIZES = {
    "shell": (4096, 2048, 2048),
    "floor": (4096, 2048, 4096),
    "car": (2048, 1024, 2048),
    "left": (2048, 1024, 2048),
    "hero_writing": (1024, 512, 512),
    "hero_videos": (1024, 512, 512),
    "hero_3d": (1024, 512, 512),
}
DEFAULT = (2048, 1024, 1024)
# Atlases that also get a tangent-space normal map: size. Relief is what makes reflections break up like real surfaces.
NORMALS = {"shell": 2048, "floor": 2048, "left": 1024, "right": 1024, "props": 1024, "car": 1024}
HERO_VIEW = (0.1, -5.7, 1.75)
ROOM_CENTRE = (0.0, 6.0, 1.8)
# Extra texel density for things the camera gets close to.
WEIGHT = {"sheet_": 6.0}
SKIP_GROUPS = {"screens"}


def log(msg):
    print(f"[bake] {msg}", flush=True)


def activate(obj):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


# --------------------------------------------------------------------------- UVs

_uv_ok = {}


def uv_overlap(me, layer_name, res=256):
    """Share of UV area covered more than once, by rasterising the layout. 0 = a clean unique unwrap."""
    n = len(me.loops)
    uv = np.zeros(n * 2, dtype=np.float32)
    me.uv_layers[layer_name].uv.foreach_get("vector", uv)
    uv = uv.reshape(-1, 2)
    if uv.min() < -0.01 or uv.max() > 1.01:
        return 1.0
    me.calc_loop_triangles()
    tri = np.zeros(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    t = uv[tri.reshape(-1, 3)] * res
    grid = np.zeros((res, res), dtype=np.int16)
    lo = np.clip(np.floor(t.min(axis=1)).astype(int), 0, res - 1)
    hi = np.clip(np.ceil(t.max(axis=1)).astype(int), 0, res - 1)
    for (a, b, c), (x0, y0), (x1, y1) in zip(t, lo, hi):
        if x1 <= x0 or y1 <= y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        w0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
        w1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
        inside = (w0 > 0.02) & (w1 > 0.02) & (1 - w0 - w1 > 0.02)
        grid[y0:y1, x0:x1] += inside
    covered = (grid > 0).sum()
    return float((grid > 1).sum() / max(1, covered))


def unit_uvs(obj):
    """Give the object a clean 0..1 layout in a layer named 'unit'. Reuses the asset's own UVs when they are usable."""
    me = obj.data
    key = obj.get("asset") or me.get("src") or me.name
    usable = False
    if me.uv_layers.get("UVMap"):
        if key not in _uv_ok:
            overlap = uv_overlap(me, "UVMap")
            _uv_ok[key] = overlap < 0.04
            if not _uv_ok[key]:
                log(f"  {key}: own UVs overlap {overlap:.2f}; unwrapping instead")
        usable = _uv_ok[key]
    if not me.uv_layers.get("unit"):
        me.uv_layers.new(name="unit")
    if usable:
        buf = np.zeros(len(me.loops) * 2, dtype=np.float32)
        me.uv_layers["UVMap"].uv.foreach_get("vector", buf)
        me.uv_layers["unit"].uv.foreach_set("vector", buf)
        return
    activate(obj)
    me.uv_layers.active = me.uv_layers["unit"]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004, area_weight=0.0, correct_aspect=True)
    bpy.ops.uv.pack_islands(margin=0.006, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def simplify(obj, hero):
    """Cut scanned detail down to what its size on screen can show. Returns the new triangle count."""
    count = kit.tris([obj])
    area = world_area(obj)
    budget = max(200, min(9000, area * (8000 if hero else 2000)))
    if obj.name.startswith(("sheet_", "screen_")) or count <= budget * 1.2:
        return count
    if obj.data.shape_keys:
        obj.shape_key_clear()
    mod = obj.modifiers.new("lod", "DECIMATE")
    mod.ratio = max(0.12, budget / count)
    activate(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return kit.tris([obj])


def cull_unseen(obj):
    """Drop shell faces that point away from both the room and the viewer outside the door. Tiles of wall and floor
    keep only the side that is seen: their edges butt against the next tile, and light or dark baked there bleeds
    into the visible side as a line along the join."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    mw = obj.matrix_world
    rot = mw.to_3x3()
    doomed = []
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        n = (rot @ f.normal).normalized()
        tile = {"wall_bay": abs(n.x), "wall_back": abs(n.y), "wall_front": abs(n.y), "floor": abs(n.z)}.get(obj.name.split(".")[0])
        if tile is not None and tile < 0.9:
            doomed.append(f)
        elif n.dot(Vector(ROOM_CENTRE) - c) <= 0.02 and n.dot(Vector(HERO_VIEW) - c) <= 0.02:
            doomed.append(f)
    if doomed and len(doomed) < len(bm.faces):
        bmesh.ops.delete(bm, geom=doomed, context="FACES")
        bm.to_mesh(me)
    bm.free()


def world_area(obj):
    me = obj.data
    sx, sy, sz = obj.matrix_world.to_scale()
    areas = np.zeros(len(me.polygons), dtype=np.float32)
    me.polygons.foreach_get("area", areas)
    return float(areas.sum()) * (abs(sx * sy * sz) ** (2 / 3))


def pack_squares(sides, pads):
    """Shelf-pack squares, each with its own padding, into the unit square. Returns the scale that fits and the origins."""
    order = sorted(range(len(sides)), key=lambda i: -sides[i])

    def attempt(k):
        x = y = row = 0.0
        pos = [None] * len(sides)
        for i in order:
            s = sides[i] * k + pads[i]
            if s > 1:
                return None
            if x + s > 1:
                x, y, row = 0.0, y + row, 0.0
            if y + s > 1:
                return None
            pos[i] = (x, y)
            x += s
            row = max(row, s)
        return pos

    lo, hi = 0.0, 1.0 / max(sides)
    best = None
    for _ in range(40):
        mid = (lo + hi) / 2
        got = attempt(mid)
        if got:
            best, lo = (mid, got), mid
        else:
            hi = mid
    return best


def atlas_uvs(objs, size, coarsest):
    """Place every object's unit layout as a square in the group atlas, sized by surface area."""
    sides = []
    for o in objs:
        weight = o.get("texel_weight") or next((w for prefix, w in WEIGHT.items() if o.name.startswith(prefix)), 1.0)
        # A one-texel object only needs room for its bake margin.
        sides.append(1e-3 if o.get("one_texel") else math.sqrt(max(world_area(o), 1e-4) * weight))
    # Measured on the coarsest map that shares this layout. Neighbours that sit too close bleed into each other
    # through the denoiser and the mipmaps, and show up as bright lines along edges.
    pads = [(4.0 if o.get("one_texel") else 14.0) / coarsest for o in objs]
    k, origins = pack_squares(sides, pads)
    for o, side, pad, (ox, oy) in zip(objs, sides, pads, origins):
        me = o.data
        if not me.uv_layers.get("atlas"):
            me.uv_layers.new(name="atlas")
        buf = np.zeros(len(me.loops) * 2, dtype=np.float32)
        if o.get("one_texel"):
            # Pins, hooks, chain links: one colour and one light value each, from the middle of their square.
            buf = buf.reshape(-1, 2) + np.array([ox + (side * k + pad) / 2, oy + (side * k + pad) / 2], dtype=np.float32)
        else:
            me.uv_layers["unit"].uv.foreach_get("vector", buf)
            buf = buf.reshape(-1, 2) * (side * k) + np.array([ox + pad / 2, oy + pad / 2], dtype=np.float32)
        me.uv_layers["atlas"].uv.foreach_set("vector", buf.ravel())
    total = sum(world_area(o) for o in objs)
    used = sum((s * k) ** 2 for s in sides)
    return math.sqrt(used * size * size / max(total, 1e-6)), used


# --------------------------------------------------------------------------- materials during baking

def bake_node(mat, image):
    nt = mat.node_tree
    node = nt.nodes.get("__bake") or nt.nodes.new("ShaderNodeTexImage")
    node.name = "__bake"
    node.image = image
    for n in nt.nodes:
        n.select = False
    node.select = True
    nt.nodes.active = node


def principled(mat):
    return next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def rewire(mat, channel):
    """Route one channel of the Principled BSDF to an emission shader. Returns an undo function."""
    nt = mat.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    bsdf = principled(mat)
    if not out or not bsdf or not out.inputs["Surface"].is_linked:
        return lambda: None
    original = out.inputs["Surface"].links[0].from_socket
    made = []
    emit = nt.nodes.new("ShaderNodeEmission")
    made.append(emit)

    def feed(socket, target):
        if socket.is_linked:
            nt.links.new(socket.links[0].from_socket, target)
        elif hasattr(socket.default_value, "__len__"):
            target.default_value = socket.default_value
        else:
            target.default_value = socket.default_value

    if channel == "color":
        feed(bsdf.inputs["Base Color"], emit.inputs["Color"])
    else:
        comb = nt.nodes.new("ShaderNodeCombineColor")
        made.append(comb)
        comb.inputs["Red"].default_value = 1.0
        feed(bsdf.inputs["Roughness"], comb.inputs["Green"])
        feed(bsdf.inputs["Metallic"], comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    def undo():
        nt.links.new(original, out.inputs["Surface"])
        for n in made:
            nt.nodes.remove(n)
    return undo


def new_image(name, size, is_float=False, color=True):
    img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=is_float)
    if not color:
        img.colorspace_settings.name = "Non-Color"
    return img


def save_png(img, path):
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


def denoise(img):
    """Cycles ignores its denoiser when baking, so run the finished light map through the compositor's."""
    w, h = img.size
    src, dst = os.path.join(kit.WORK, "light_in.exr"), os.path.join(kit.WORK, "light_out.exr")
    img.filepath_raw, img.file_format = src, "OPEN_EXR"
    img.save()
    sc = bpy.data.scenes.new("denoise")
    tree = bpy.data.node_groups.new("denoise", "CompositorNodeTree")
    sc.compositing_node_group = tree
    load, dn, out = (tree.nodes.new(t) for t in ("CompositorNodeImage", "CompositorNodeDenoise", "NodeGroupOutput"))
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    load.image = bpy.data.images.load(src, check_existing=False)
    load.image.colorspace_settings.name = "Non-Color"
    tree.links.new(load.outputs[0], dn.inputs["Image"])
    tree.links.new(dn.outputs[0], out.inputs[0])
    sc.render.engine, sc.cycles.samples = "CYCLES", 1
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "32"
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath, sc.render.use_compositing = dst, True
    sc.camera = bpy.data.objects.new("denoise_cam", bpy.data.cameras.new("denoise_cam"))
    sc.collection.objects.link(sc.camera)
    bpy.ops.render.render(write_still=True, scene=sc.name)
    result = bpy.data.images.load(dst, check_existing=False)
    result.colorspace_settings.name = "Non-Color"
    px = np.zeros(w * h * 4, dtype=np.float32)
    result.pixels.foreach_get(px)
    img.pixels.foreach_set(px)
    for im in (load.image, result):
        bpy.data.images.remove(im)
    bpy.data.objects.remove(sc.camera)
    bpy.data.scenes.remove(sc)
    bpy.data.node_groups.remove(tree)


def encode_light(img, path):
    """Float light -> 8-bit, storing sRGB(value / LIGHT_RANGE) so the browser decodes it back to linear."""
    w, h = img.size
    px = np.zeros(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    # The extra square root spends the 8 bits where a high-contrast scene needs them: in the shadows.
    v = np.sqrt(np.clip(px[:, :3] / LIGHT_RANGE, 0.0, 1.0))
    enc = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055)
    out = bpy.data.images.new("__enc", w, h, alpha=False)
    out.colorspace_settings.name = "Non-Color"
    buf = np.ones((w * h, 4), dtype=np.float32)
    buf[:, :3] = enc
    out.pixels.foreach_set(buf.ravel())
    save_png(out, path)
    bpy.data.images.remove(out)
    return float(np.percentile(px[:, :3].max(axis=1), 99.5))


# --------------------------------------------------------------------------- main

def split_emitters(objs):
    """Faces whose material glows become their own unbaked objects, one per material."""
    out = []
    for o in list(objs):
        slots = [i for i, s in enumerate(o.material_slots) if s.material and s.material.get("emissive")]
        if not slots:
            continue
        if len(slots) == len(o.material_slots):
            objs.remove(o)
            out.append(o)
            continue
        activate(o)
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(o.data)
        for f in bm.faces:
            f.select = f.material_index in slots
        bmesh.update_edit_mesh(o.data)
        before = set(bpy.data.objects)
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        out += [n for n in bpy.data.objects if n not in before]
    for e in out:
        e["group"] = "emit"
    return out


PROBE_MAX = 6.0  # radiance ceiling for the reflection probe, so a bare bulb cannot swamp every reflection


PROBE_AT = (-0.9, 1.6, 1.6)  # clear floor, away from the work light and the car; the site reads this from the manifest


def render_probe(samples):
    """A panorama from the middle of the room, for glossy surfaces to mirror."""
    scene = bpy.context.scene
    for o in scene.objects:
        if o.type == "LIGHT":
            o.visible_camera = False
    cam_data = bpy.data.cameras.new("probe")
    cam_data.type = "PANO"
    cam_data.panorama_type = "EQUIRECTANGULAR"
    probe = bpy.data.objects.new("probe", cam_data)
    probe.location = PROBE_AT
    probe.rotation_euler = (math.radians(90), 0, 0)
    scene.collection.objects.link(probe)
    scene.camera = probe
    scene.cycles.samples = max(64, samples // 2)
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1024, 512
    scene.render.image_settings.file_format = "HDR"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    path = os.path.join(OUT, "probe.hdr")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(probe)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.zeros(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    peak = px[:, :3].max(axis=1, keepdims=True)
    px[:, :3] *= np.minimum(1.0, PROBE_MAX / np.maximum(peak, 1e-6))
    out = bpy.data.images.new("probe_out", w, h, alpha=False, float_buffer=True)
    out.pixels.foreach_set(px.ravel())
    out.filepath_raw = path
    out.file_format = "HDR"
    out.save()
    log(f"probe rendered, mean radiance {px[:, :3].mean():.3f}")


def main():
    scale = float(kit.arg("scale", 1.0))
    samples = int(kit.arg("samples", 128))
    only = str(kit.arg("groups", "")).split(",") if kit.arg("groups") else None
    bpy.ops.wm.open_mainfile(filepath=os.path.join(kit.WORK, "garage.blend"))
    os.makedirs(OUT, exist_ok=True)
    scene = bpy.context.scene
    kit.setup_cycles(samples=samples)
    scene.cycles.use_adaptive_sampling = False
    scene.render.bake.margin = 6
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_clear = True
    if kit.arg("probe-only"):
        return render_probe(samples)
    geometry_only = bool(kit.arg("geometry-only"))   # redo UVs and the export, keep the baked textures
    if not only and not geometry_only:
        for f in os.listdir(OUT):
            if f.endswith(".png"):
                os.remove(os.path.join(OUT, f))

    meshes = [o for o in scene.objects if o.type == "MESH"]
    for o in meshes:
        if o.data.users > 1:
            src = o.data.name
            o.data = o.data.copy()
            o.data["src"] = src
    # Clickable areas: the union of everything tagged with the same hotspot id.
    hotspots = {}
    for o in meshes:
        hid = o.get("hotspot")
        if not hid:
            continue
        lo, hi = kit.lib.bounds(o)
        h = hotspots.setdefault(hid, dict(lo=lo.copy(), hi=hi.copy(), groups=set()))
        for i in range(3):
            h["lo"][i] = min(h["lo"][i], lo[i])
            h["hi"][i] = max(h["hi"][i], hi[i])
        h["groups"].add(o.get("group", "props"))
    for h in hotspots.values():
        h["groups"] = {ATLAS.get(g, "props") for g in h["groups"] if g not in SKIP_GROUPS}
    emitters = split_emitters(meshes)
    groups = {}
    before = kit.tris(meshes)
    for o in meshes:
        g = o.get("group", "props")
        if g in SKIP_GROUPS:
            continue
        atlas = ATLAS.get(g, "props")
        if g in ("shell", "floor"):
            cull_unseen(o)
        simplify(o, atlas.startswith("hero") or atlas == "car")
        # Too small to deserve an unwrap.
        if world_area(o) < 0.012 and not o.name.startswith(("sheet_", "screen_")):
            o["one_texel"] = True
        groups.setdefault(atlas, []).append(o)
    log(f"{len(meshes)} meshes in {len(groups)} atlases, {len(emitters)} emitters, "
        f"{before:,} -> {kit.tris(meshes):,} triangles")

    # Outer wall faces were culled above, so sun could now slip in along the wall foot. Block it from outside;
    # these exist only for the bake and are not exported.
    import plan
    hw, front, depth = plan.ROOM["width"] / 2, plan.ROOM["front"], plan.ROOM["depth"]
    for sx in (-1, 1):
        kit.box("sun_blocker", (0.2, depth + front, plan.ROOM["eave"] + 0.1), loc=(sx * (hw + 0.12), (depth - front) / 2, -0.2), material="concrete")
    kit.box("sun_blocker", (2 * hw + 1, depth + front + 1, 0.1), loc=(0, (depth - front) / 2, -0.4), material="concrete")

    report = {}
    joined = []
    for g, objs in sorted(groups.items()):
        csize, osize, lsize = (int(s * scale) for s in SIZES.get(g, DEFAULT))
        t0 = time.time()
        for o in objs:
            if not o.get("one_texel"):
                unit_uvs(o)
        density, used = atlas_uvs(objs, csize, min(osize, lsize))
        # Bake in world space, or world-scale textures shift and stretch with whichever object the others join onto.
        for o in objs:
            flipped = o.matrix_world.determinant() < 0
            o.data.transform(o.matrix_world)
            if flipped:
                o.data.flip_normals()
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
        bpy.context.view_layer.update()
        base = objs[0]
        if len(objs) > 1:
            with bpy.context.temp_override(active_object=base, selected_editable_objects=objs, selected_objects=objs,
                                           object=base):
                bpy.ops.object.join()
        base.name = f"g_{g}"
        base.data.uv_layers.active = base.data.uv_layers["atlas"]
        joined.append((g, base))
        report[g] = dict(normal=g in NORMALS, tris=kit.tris([base]), texels_per_m=round(density), fill=round(used, 2), size=csize)
        log(f"{g}: {report[g]} (uv {time.time() - t0:.1f}s)")

    for g, obj in joined:
        if geometry_only or (only and g not in only):
            continue
        csize, osize, lsize = (int(s * scale) for s in SIZES.get(g, DEFAULT))
        mats = [s.material for s in obj.material_slots if s.material and s.material.use_nodes]
        activate(obj)
        t0 = time.time()

        # Colour and ORM: route the channel to emission and bake that.
        scene.cycles.samples = 8
        scene.cycles.use_denoising = False
        for channel, size, is_color in (("color", csize, True), ("orm", osize, False)):
            img = new_image(f"{g}_{channel}", size, color=is_color)
            undo = []
            for m in mats:
                bake_node(m, img)
                undo.append(rewire(m, channel))
            bpy.ops.object.bake(type="EMIT", uv_layer="atlas", margin=6, use_clear=True)
            for u in undo:
                u()
            save_png(img, os.path.join(OUT, f"{g}_{channel}.png"))
            bpy.data.images.remove(img)

        if g in NORMALS:
            img = new_image(f"{g}_normal", int(NORMALS[g] * scale), color=False)
            for m in mats:
                bake_node(m, img)
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", uv_layer="atlas", margin=6, use_clear=True)
            save_png(img, os.path.join(OUT, f"{g}_normal.png"))
            bpy.data.images.remove(img)

        # Light: diffuse direct + indirect, no surface colour.
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
        img = new_image(f"{g}_light", lsize, is_float=True, color=False)
        for m in mats:
            bake_node(m, img)
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, uv_layer="atlas", margin=6, use_clear=True)
        denoise(img)
        peak = encode_light(img, os.path.join(OUT, f"{g}_light.png"))
        bpy.data.images.remove(img)
        log(f"{g}: baked in {time.time() - t0:.0f}s, light p99.5 = {peak:.2f}")

    if not only and not geometry_only:
        render_probe(samples)

    # Export geometry: one plain material per group, atlas UVs only.
    export = []
    for g, obj in joined:
        me = obj.data
        for layer in [l for l in me.uv_layers if l.name != "atlas"]:
            me.uv_layers.remove(layer)
        me.uv_layers[0].name = "UVMap"
        mat = bpy.data.materials.new(f"bake_{g}")
        me.materials.clear()
        me.materials.append(mat)
        export.append(obj)
    for e in emitters:
        e.name = f"emit_{e.material_slots[0].material.name}_{e.name}"[:60]
        export.append(e)
    export += [o for o in scene.objects if o.type == "MESH" and o.get("group") in SKIP_GROUPS]
    for o in scene.objects:
        o.select_set(o in export)
    path = os.path.join(OUT, "garage.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_extras=True, export_cameras=False, export_lights=False,
                              export_animations=False, export_tangents=False, export_materials="EXPORT",
                              export_image_format="NONE")
    log(f"exported {path} {os.path.getsize(path) / 1e6:.1f} MB")
    # Everything the site needs besides geometry and textures, in three.js space (x, z up -> y, -y -> z).
    import json

    def three(v):
        return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]

    views = {}
    for o in scene.objects:
        if o.type == "CAMERA" and o.name.startswith("cam_"):
            views[o.name[4:]] = dict(position=three(o.location), target=three(o["target"]), lens=o.data.lens)
    spots = {}
    for hid, h in hotspots.items():
        c, half = (h["lo"] + h["hi"]) / 2, (h["hi"] - h["lo"]) / 2
        spots[hid] = dict(center=three(c), half=[round(half.x, 4), round(half.z, 4), round(half.y, 4)],
                          groups=sorted(h["groups"]))
    lamps = [dict(name=o.name, position=three(o.matrix_world.translation), color=[round(c, 4) for c in o.data.color],
                  power=round(o.data.energy, 1)) for o in scene.objects if o.type == "LIGHT"]
    # What the site needs to draw the haze: where the sun comes from and the holes it comes through.
    import plan
    room = plan.ROOM
    sk, win = plan.SKYLIGHT, plan.WINDOW
    haze = dict(travel=three(Vector(plan.SUN["travel"]).normalized()), ridge=room["ridge"],
                slope=(room["ridge"] - room["eave"]) / (room["width"] / 2), x=[sk["x0"], sk["x1"]], panes=list(sk["panes"]),
                skylights=[[side, -yb, -ya] for side, ya, yb, kind in plan.SKYLIGHTS if kind == "sun"],
                window=dict(x=[win["x0"], win["x1"]], y=[win["z0"], win["z1"]], z=-room["depth"]))
    box3 = dict(min=[-room["width"] / 2, 0, -room["depth"]], max=[room["width"] / 2, 4.6, room["front"]], probe=three(PROBE_AT))
    manifest = dict(haze=haze, room=box3, groups=report, light_range=LIGHT_RANGE, views=views, hotspots=spots, lights=lamps)
    json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)


main()
