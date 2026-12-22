"""Toolkit for the garage scene scripts: assets, materials, grime, cameras, renders.

Coordinates: metres, +Y into the garage, +X right, Z up, floor at z = 0.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CACHE = os.path.join(HERE, "cache")
WORK = os.path.join(HERE, "work")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "blender"))

import lib  # noqa: E402  (shared mesh helpers from the earlier build)
from lib import box, cyl, prism, ring, sphere, torus, srgb  # noqa: E402,F401

R = math.radians
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    """--name value, or a bare --name flag (returns True)."""
    flag = f"--{name}"
    if flag not in ARGS:
        return default
    i = ARGS.index(flag)
    if i + 1 < len(ARGS) and not ARGS[i + 1].startswith("--"):
        return ARGS[i + 1]
    return True


# --------------------------------------------------------------------------- scene

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    os.makedirs(WORK, exist_ok=True)
    return scene


def collection(name):
    col = bpy.data.collections.get(name)
    if not col:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def move_to(obj, col_name):
    col = collection(col_name)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def tag(obj, group=None, hotspot=None, **props):
    """group = bake atlas; hotspot = id of the site section this object opens."""
    if group:
        obj["group"] = group
    if hotspot:
        obj["hotspot"] = hotspot
    for k, v in props.items():
        obj[k] = v
    return obj


# --------------------------------------------------------------------------- materials

def _principled(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]


def flat(name, color, rough=0.6, metal=0.0, emit=0.0, emit_color=None, alpha=1.0):
    """Untextured material. color is a hex string."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, tree, bsdf = _principled(name)
    col = srgb(color)
    m.diffuse_color = col
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit:
        bsdf.inputs["Emission Color"].default_value = srgb(emit_color or color)
        bsdf.inputs["Emission Strength"].default_value = emit
        m["emissive"] = True
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
    return m


def _image(path, non_color=False):
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def _tex_file(tex, kind):
    base = os.path.join(CACHE, "textures", tex)
    for ext in ("jpg", "png"):
        p = os.path.join(base, f"{kind}.{ext}")
        if os.path.exists(p):
            return p
    return None


def grime_group():
    """One shared dirt pass for every built surface: cavity dirt, dust on top faces, drips on walls.

    Inputs: Color, Roughness, Amount. Outputs: Color, Roughness.
    """
    name = "Grime"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    iface = g.interface
    iface.new_socket("Color", in_out="INPUT", socket_type="NodeSocketColor")
    iface.new_socket("Roughness", in_out="INPUT", socket_type="NodeSocketFloat")
    amt = iface.new_socket("Amount", in_out="INPUT", socket_type="NodeSocketFloat")
    amt.default_value = 1.0
    iface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    iface.new_socket("Roughness", in_out="OUTPUT", socket_type="NodeSocketFloat")
    n, link = g.nodes, g.links.new
    gin, gout = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    geo = n.new("ShaderNodeNewGeometry")
    coord = n.new("ShaderNodeTexCoord")

    def math_node(op, a=None, b=None):
        node = n.new("ShaderNodeMath")
        node.operation = op
        node.use_clamp = True
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                node.inputs[i].default_value = v
            else:
                link(v, node.inputs[i])
        return node.outputs[0]

    def noise(scale, detail=6.0, stretch=None):
        node = n.new("ShaderNodeTexNoise")
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        if stretch:
            mp = n.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = stretch
            link(coord.outputs["Object"], mp.inputs["Vector"])
            link(mp.outputs["Vector"], node.inputs["Vector"])
        else:
            link(coord.outputs["Object"], node.inputs["Vector"])
        return node.outputs["Fac"]

    def ramp(value, lo, hi):
        node = n.new("ShaderNodeMapRange")
        node.inputs["From Min"].default_value = lo
        node.inputs["From Max"].default_value = hi
        link(value, node.inputs["Value"])
        return node.outputs["Result"]

    # Cavity dirt: darker where surfaces meet.
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.35
    ao.samples = 8
    cavity = math_node("SUBTRACT", 1.0, ramp(ao.outputs["AO"], 0.35, 0.95))
    cavity = math_node("MULTIPLY", cavity, ramp(noise(3.0), 0.25, 0.75))
    # Dust settling on upward faces.
    sep = n.new("ShaderNodeSeparateXYZ")
    link(geo.outputs["Normal"], sep.inputs[0])
    dust = math_node("MULTIPLY", ramp(sep.outputs["Z"], 0.55, 1.0), ramp(noise(1.6), 0.3, 0.8))
    # Drips: noise stretched down vertical faces.
    wall = math_node("SUBTRACT", 1.0, math_node("ABSOLUTE", sep.outputs["Z"]))
    drips = math_node("MULTIPLY", ramp(noise(2.2, 3.0, (9.0, 9.0, 0.35)), 0.56, 0.8), ramp(wall, 0.6, 1.0))
    # Broad blotches so no large surface is uniform.
    blotch = ramp(noise(0.45, 4.0), 0.35, 0.8)

    dirt = math_node("MAXIMUM", cavity, math_node("MULTIPLY", drips, 0.8))
    dirt = math_node("MAXIMUM", dirt, math_node("MULTIPLY", blotch, 0.35))
    dirt = math_node("MULTIPLY", dirt, gin.outputs["Amount"])

    dark = n.new("ShaderNodeMixRGB")
    dark.blend_type = "MULTIPLY"
    dark.inputs["Color2"].default_value = srgb("#3a322a")
    link(dirt, dark.inputs["Fac"])
    link(gin.outputs["Color"], dark.inputs["Color1"])
    dusty = n.new("ShaderNodeMixRGB")
    dusty.inputs["Color2"].default_value = srgb("#8d8474")
    link(math_node("MULTIPLY", math_node("MULTIPLY", dust, 0.4), gin.outputs["Amount"]), dusty.inputs["Fac"])
    link(dark.outputs["Color"], dusty.inputs["Color1"])
    link(dusty.outputs["Color"], gout.inputs["Color"])

    rough = math_node("ADD", gin.outputs["Roughness"], math_node("MULTIPLY", math_node("MAXIMUM", dirt, dust), 0.3))
    link(rough, gout.inputs["Roughness"])
    return g


def textured(name, tex, tile=2.0, tint="#ffffff", rough=1.0, rough_add=0.0, bump=0.4, metal=0.0, grime=1.0,
             rotate=0.0, value=1.0, puddles=0.0):
    """Tiling PBR material from a cached Poly Haven texture set, box-projected in object space.

    tile = metres per repeat. No UVs needed; height comes from the displacement map as bump.
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, tree, bsdf = _principled(name)
    n, link = tree.nodes, tree.links.new
    coord = n.new("ShaderNodeTexCoord")
    mapping = n.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1 / tile,) * 3
    mapping.inputs["Rotation"].default_value = (0, 0, rotate)
    link(coord.outputs["Object"], mapping.inputs["Vector"])

    def tex_node(kind, non_color):
        path = _tex_file(tex, kind)
        if not path:
            return None
        node = n.new("ShaderNodeTexImage")
        node.image = _image(path, non_color)
        node.projection = "BOX"
        node.projection_blend = 0.15
        link(mapping.outputs["Vector"], node.inputs["Vector"])
        return node

    diff = tex_node("diff", False)
    color = diff.outputs["Color"]
    if tint != "#ffffff" or value != 1.0:
        mul = n.new("ShaderNodeMixRGB")
        mul.blend_type = "MULTIPLY"
        mul.inputs["Fac"].default_value = 1.0
        c = srgb(tint)
        mul.inputs["Color2"].default_value = (c[0] * value, c[1] * value, c[2] * value, 1)
        link(color, mul.inputs["Color1"])
        color = mul.outputs["Color"]
    rnode = tex_node("rough", True)
    rmath = n.new("ShaderNodeMath")
    rmath.operation = "MULTIPLY_ADD"
    rmath.use_clamp = True
    rmath.inputs[1].default_value = rough
    rmath.inputs[2].default_value = rough_add
    if rnode:
        link(rnode.outputs["Color"], rmath.inputs[0])
    else:
        rmath.inputs[0].default_value = 0.7
    roughness = rmath.outputs[0]

    if grime > 0:
        gnode = n.new("ShaderNodeGroup")
        gnode.node_tree = grime_group()
        gnode.inputs["Amount"].default_value = grime
        link(color, gnode.inputs["Color"])
        link(roughness, gnode.inputs["Roughness"])
        color, roughness = gnode.outputs["Color"], gnode.outputs["Roughness"]
    wet = None
    if puddles > 0:
        # Standing water in the low spots: broad noise picks the patches, they go dark and glossy.
        pn = n.new("ShaderNodeTexNoise")
        pn.inputs["Scale"].default_value = 0.55
        pn.inputs["Detail"].default_value = 3.0
        pn.inputs["Roughness"].default_value = 0.55
        link(coord.outputs["Object"], pn.inputs["Vector"])
        pr = n.new("ShaderNodeMapRange")
        pr.interpolation_type = "SMOOTHSTEP"
        pr.inputs["From Min"].default_value = 0.62 - 0.14 * puddles
        pr.inputs["From Max"].default_value = 0.66 - 0.1 * puddles
        link(pn.outputs["Fac"], pr.inputs["Value"])
        wet = pr.outputs["Result"]
        dark = n.new("ShaderNodeMixRGB")
        dark.blend_type = "MULTIPLY"
        dark.inputs["Color2"].default_value = (0.35, 0.35, 0.36, 1)
        link(wet, dark.inputs["Fac"])
        link(color, dark.inputs["Color1"])
        color = dark.outputs["Color"]
        gloss = n.new("ShaderNodeMixRGB")
        gloss.inputs["Color2"].default_value = (0.07, 0.07, 0.07, 1)
        link(wet, gloss.inputs["Fac"])
        link(roughness, gloss.inputs["Color1"])
        roughness = gloss.outputs["Color"]
    link(color, bsdf.inputs["Base Color"])
    link(roughness, bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = metal

    disp = tex_node("disp", True) if bump > 0 else None
    if disp:
        b = n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.02
        if wet is not None:
            # Water lies flat: fade the surface relief out under it.
            flat = n.new("ShaderNodeMath")
            flat.operation = "MULTIPLY"
            inv = n.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            link(wet, inv.inputs[1])
            flat.inputs[1].default_value = bump
            link(inv.outputs[0], flat.inputs[0])
            link(flat.outputs[0], b.inputs["Strength"])
        link(disp.outputs["Color"], b.inputs["Height"])
        link(b.outputs["Normal"], bsdf.inputs["Normal"])
    m.diffuse_color = srgb(tint)
    return m


def painted(name, color, rough=0.55, metal=0.0, grime=1.0, chip="#2b2622", chip_amount=0.35):
    """Flat paint with the shared grime and noise-driven chipping (for built props)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, tree, bsdf = _principled(name)
    n, link = tree.nodes, tree.links.new
    coord = n.new("ShaderNodeTexCoord")
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 22.0
    noise.inputs["Detail"].default_value = 8.0
    link(coord.outputs["Object"], noise.inputs["Vector"])
    rng = n.new("ShaderNodeMapRange")
    rng.inputs["From Min"].default_value = 0.62 - 0.1 * chip_amount
    rng.inputs["From Max"].default_value = 0.7
    link(noise.outputs["Fac"], rng.inputs["Value"])
    mix = n.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = srgb(color)
    mix.inputs["Color2"].default_value = srgb(chip)
    fac = n.new("ShaderNodeMath")
    fac.operation = "MULTIPLY"
    fac.inputs[1].default_value = chip_amount
    link(rng.outputs["Result"], fac.inputs[0])
    link(fac.outputs[0], mix.inputs["Fac"])
    gnode = n.new("ShaderNodeGroup")
    gnode.node_tree = grime_group()
    gnode.inputs["Amount"].default_value = grime
    gnode.inputs["Roughness"].default_value = rough
    link(mix.outputs["Color"], gnode.inputs["Color"])
    link(gnode.outputs["Color"], bsdf.inputs["Base Color"])
    link(gnode.outputs["Roughness"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = metal
    m.diffuse_color = srgb(color)
    return m


# --------------------------------------------------------------------------- assets

_asset_cache = {}


def asset(ident, loc=(0, 0, 0), rz=0.0, scale=1.0, group="props", decimate=None, name=None, rx=0.0, ry=0.0):
    """Place a cached Poly Haven model as one mesh object. rz is degrees. decimate = keep ratio."""
    key = (ident, decimate)
    if key not in _asset_cache:
        path = os.path.join(CACHE, "models", ident, f"{ident}.gltf")
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        meshes = [o for o in new if o.type == "MESH"]
        extras = [o for o in new if o.type != "MESH"]
        bpy.context.view_layer.update()
        for o in meshes:
            world = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = world
        bpy.context.view_layer.update()
        base = meshes[0]
        if len(meshes) > 1:
            with bpy.context.temp_override(active_object=base, selected_editable_objects=meshes,
                                           selected_objects=meshes, object=base):
                bpy.ops.object.join()
        for o in extras:
            bpy.data.objects.remove(o)
        base.data.transform(base.matrix_world)
        base.matrix_world = Matrix.Identity(4)
        if decimate and decimate < 1:
            mod = base.modifiers.new("dec", "DECIMATE")
            mod.ratio = decimate
            with bpy.context.temp_override(active_object=base, object=base, selected_objects=[base]):
                bpy.ops.object.modifier_apply(modifier=mod.name)
        # Some files are exported in the wrong unit; correct against the published size.
        info_path = os.path.join(CACHE, "models", ident, "info.json")
        if os.path.exists(info_path):
            import json
            want = max(json.load(open(info_path)).get("dimensions") or [0]) / 1000
            # Measure the vertices themselves: object dimensions can be stale straight after an import.
            xs = [v.co for v in base.data.vertices]
            got = max(max(c[i] for c in xs) - min(c[i] for c in xs) for i in range(3)) if xs else 0
            if want > 0 and got > 0 and not 0.8 < got / want < 1.25:
                print(f"[kit] {ident}: rescaled x{want / got:.3f} to match its published size")
                base.data.transform(Matrix.Scale(want / got, 4))
                base.data.update()
        base.name = f"src_{ident}"
        for c in list(base.users_collection):
            c.objects.unlink(base)
        _asset_cache[key] = base
    src = _asset_cache[key]
    ob = bpy.data.objects.new(name or ident, src.data)
    ob.location = loc
    ob.rotation_euler = Euler((R(rx), R(ry), R(rz)))
    ob.scale = (scale,) * 3
    collection("props").objects.link(ob)
    tag(ob, group=group, asset=ident)
    bpy.context.view_layer.update()
    return ob


def size(ob):
    lo, hi = lib.bounds(ob)
    return hi - lo


def rest_on(ob, z):
    """Lift or lower the object so its lowest point sits exactly at z."""
    lo, _ = lib.bounds(ob)
    ob.location.z += z - lo.z
    bpy.context.view_layer.update()
    return ob


def tris(objs=None):
    objs = objs or [o for o in bpy.context.scene.objects if o.type == "MESH"]
    return sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons)


# --------------------------------------------------------------------------- lights

def area_light(name, loc, size_xy, power, color="#ffffff", rot=(0, 0, 0), spread=None):
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "RECTANGLE"
    data.size, data.size_y = size_xy
    data.energy = power
    data.color = srgb(color)[:3]
    if spread:
        data.spread = R(spread)
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    ob.rotation_euler = Euler([R(a) for a in rot])
    collection("lights").objects.link(ob)
    ob.visible_camera = False
    return ob


def point_light(name, loc, power, color="#ffffff", radius=0.05):
    data = bpy.data.lights.new(name, "POINT")
    data.energy = power
    data.color = srgb(color)[:3]
    data.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    collection("lights").objects.link(ob)
    ob.visible_camera = False
    return ob


def spot_light(name, loc, target, power, color="#ffffff", angle=60, blend=0.4, radius=0.05):
    data = bpy.data.lights.new(name, "SPOT")
    data.energy = power
    data.color = srgb(color)[:3]
    data.spot_size = R(angle)
    data.spot_blend = blend
    data.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    collection("lights").objects.link(ob)
    ob.visible_camera = False
    return ob


# --------------------------------------------------------------------------- cameras and renders

def camera(name, loc, target, lens=24.0, clip_start=0.05):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.sensor_width = 36
    data.clip_start = clip_start
    data.clip_end = 200
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    ob["target"] = list(target)
    collection("cameras").objects.link(ob)
    return ob


def use_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        bpy.context.scene.cycles.device = "GPU"
    except Exception as e:  # CPU still works, just slower
        print("[kit] GPU unavailable:", e)


def setup_cycles(samples=96, res=(1280, 720), exposure=0.0):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    use_gpu()
    c = scene.cycles
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = True
    c.max_bounces = 6
    c.diffuse_bounces = 4
    c.glossy_bounces = 3
    c.caustics_reflective = c.caustics_refractive = False
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = exposure
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88


def clay_override(on=True):
    layer = bpy.context.view_layer
    if not on:
        layer.material_override = None
        return
    clay = bpy.data.materials.get("clay") or flat("clay", "#9a9a96", rough=0.9)
    layer.material_override = clay


def render(name, cam_name, samples=None, res=None):
    scene = bpy.context.scene
    scene.camera = bpy.data.objects[cam_name]
    if samples:
        scene.cycles.samples = samples
    if res:
        scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = os.path.join(WORK, f"{name}.jpg")
    bpy.ops.render.render(write_still=True)
    print(f"[render] {scene.render.filepath}")


def save(name="garage"):
    path = os.path.join(WORK, f"{name}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print(f"[save] {path}")
    return path
