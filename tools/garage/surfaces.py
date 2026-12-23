"""Layered materials for the big surfaces: walls, floor, cladding.

Everything is driven by world position, so neighbouring pieces line up and the bake matches the render.
Node count is free (it is all baked); what matters is that no square metre looks like the next one.
"""
import bpy

import kit
from kit import srgb


class Graph:
    """Small helper so the layer stacks below read as maths rather than as node plumbing."""

    def __init__(self, name):
        self.mat, self.tree, self.bsdf = kit._principled(name)
        self.n, self.link = self.tree.nodes, self.tree.links.new
        self.pos = self.n.new("ShaderNodeNewGeometry").outputs["Position"]
        sep = self.n.new("ShaderNodeSeparateXYZ")
        self.link(self.pos, sep.inputs[0])
        self.x, self.y, self.z = sep.outputs
        self._maps = {}

    def put(self, value, socket):
        if hasattr(value, "is_output"):
            self.link(value, socket)
        elif hasattr(socket.default_value, "__len__") and not hasattr(value, "__len__"):
            socket.default_value = (value, value, value, 1)
        else:
            socket.default_value = value

    def math(self, op, a, b=0.0, clamp=False):
        node = self.n.new("ShaderNodeMath")
        node.operation, node.use_clamp = op, clamp
        self.put(a, node.inputs[0])
        self.put(b, node.inputs[1])
        return node.outputs[0]

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def add(self, a, b):
        return self.math("ADD", a, b)

    def inv(self, a):
        return self.math("SUBTRACT", 1.0, a, clamp=True)

    def most(self, *values):
        out = values[0]
        for v in values[1:]:
            out = self.math("MAXIMUM", out, v)
        return out

    def ramp(self, value, lo, hi, smooth=True):
        node = self.n.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
        # Smoothstep wants rising edges; a falling ramp is the inverse of a rising one.
        self.put(value, node.inputs["Value"])
        node.inputs["From Min"].default_value, node.inputs["From Max"].default_value = min(lo, hi), max(lo, hi)
        out = node.outputs["Result"]
        return out if lo < hi else self.inv(out)

    def _mapped(self, scale, offset=(0, 0, 0)):
        node = self.n.new("ShaderNodeMapping")
        node.inputs["Scale"].default_value = scale if hasattr(scale, "__len__") else (scale,) * 3
        node.inputs["Location"].default_value = offset
        self.link(self.pos, node.inputs["Vector"])
        return node.outputs["Vector"]

    def noise(self, scale, detail=5.0, rough=0.55, seed=0.0, stretch=(1, 1, 1)):
        node = self.n.new("ShaderNodeTexNoise")
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = rough
        self.link(self._mapped(stretch, (seed * 3.7, seed * 1.9, seed * 2.3)), node.inputs["Vector"])
        return node.outputs["Fac"]

    def tex(self, name, kind, tile, offset=(0, 0, 0)):
        path = kit._tex_file(name, kind)
        if not path:
            return None
        node = self.n.new("ShaderNodeTexImage")
        node.image = kit._image(path, kind != "diff")
        node.projection, node.projection_blend = "BOX", 0.1
        self.link(self._mapped(1 / tile, offset), node.inputs["Vector"])
        return node.outputs["Color"]

    def surface(self, name, tile, offset=(0, 0, 0)):
        """(colour, roughness, height) of one scanned texture set."""
        return (self.tex(name, "diff", tile, offset), self.tex(name, "rough", tile, offset) or 0.75,
                self.tex(name, "disp", tile, offset) or 0.5)

    def mix(self, a, b, fac, blend="MIX"):
        node = self.n.new("ShaderNodeMixRGB")
        node.blend_type = blend
        self.put(fac, node.inputs["Fac"])
        self.put(a, node.inputs["Color1"])
        self.put(b, node.inputs["Color2"])
        return node.outputs["Color"]

    def tint(self, color, hexcolor, gain=1.0):
        c = srgb(hexcolor)
        return self.mix(color, (c[0] * gain, c[1] * gain, c[2] * gain, 1), 1.0, "MULTIPLY")

    def grey(self, color):
        node = self.n.new("ShaderNodeRGBToBW")
        self.link(color, node.inputs[0])
        return node.outputs[0]

    def finish(self, color, rough, height, metal=0.0, strength=1.0, distance=0.03):
        self.put(color, self.bsdf.inputs["Base Color"])
        self.put(rough, self.bsdf.inputs["Roughness"])
        self.put(metal, self.bsdf.inputs["Metallic"])
        bump = self.n.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        self.put(height, bump.inputs["Height"])
        self.link(bump.outputs["Normal"], self.bsdf.inputs["Normal"])
        return self.mat


def drips(g, top, reach, seed=0.0, amount=1.0):
    """Water stains running down from height `top`, fading over `reach` metres."""
    streak = g.ramp(g.noise(3.2, 4.0, 0.6, seed, (3.0, 3.0, 0.16)), 0.5, 0.72)
    fade = g.mul(g.ramp(g.z, top - reach, top), g.ramp(g.z, top + 0.3, top - 0.02))
    return g.mul(g.mul(streak, fade), amount)


def painted_wall(name, plaster=0.45, bare=0.3, seed=0.0, split=1.3):
    """Old two-tone workshop wall: off-white over dark green gloss, plaster patches, raw brick coming through.

    plaster: how much of the upper wall is skimmed with plaster. bare: how much paint has come off.
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    g = Graph(name)
    off = (seed * 0.37, seed * 0.61, seed * 0.13)
    pb_c, pb_r, pb_h = g.surface("painted_brick", 1.55, off)
    rb_c, rb_r, rb_h = g.surface("red_brick_plaster_patch_02", 2.1, off)
    pl_c, pl_r, pl_h = g.surface("damaged_plaster", 2.9, off)

    # Paint takes the brick's relief but not its blue: use its brightness only.
    relief = g.ramp(g.grey(pb_c), 0.08, 0.62, smooth=False)
    shade = g.add(0.35, g.mul(relief, 0.65))
    upper = g.mix((0, 0, 0, 1), srgb("#e6dfcd"), shade)
    lower = g.mix((0.004, 0.006, 0.005, 1), srgb("#35604b"), shade)
    # Neither colour is one colour: broad fading and yellowing.
    upper = g.mix(upper, g.tint(upper, "#d2bd94"), g.mul(g.ramp(g.noise(0.5, 4, 0.6, seed + 1), 0.4, 0.75), 0.7))
    lower = g.mix(lower, g.tint(lower, "#8fae9a", 2.2), g.mul(g.ramp(g.noise(0.9, 6, 0.65, seed + 2), 0.5, 0.8), 0.5))

    edge = g.add(g.z, g.mul(g.math("SUBTRACT", g.noise(9, 3, 0.5, seed + 3), 0.5), 0.035))
    is_upper = g.ramp(edge, split - 0.006, split + 0.006)
    color = g.mix(lower, upper, is_upper)
    rough = g.math("ADD", g.mul(is_upper, 0.28), g.add(0.4, g.mul(g.noise(6, 4, 0.6, seed + 4), 0.2)), clamp=True)
    height = g.mul(pb_h, 0.55)

    # Plaster skim on parts of the upper wall. The scan brings its own broken edges and brick.
    skim = g.mul(g.ramp(g.noise(0.42, 5, 0.6, seed + 5), 0.62 - 0.35 * plaster, 0.655 - 0.35 * plaster), is_upper)
    color = g.mix(color, g.tint(pl_c, "#e4e2da", 2.0), skim)
    rough = g.mix(rough, 0.85, skim)
    height = g.mix(height, g.add(0.35, g.mul(pl_h, 0.65)), skim)

    # Paint gone altogether: scattered patches, more of them low down where the damp gets in.
    damp = g.ramp(g.z, 0.75, 0.0)
    field = g.add(g.noise(1.15, 9, 0.68, seed + 6), g.mul(damp, 0.1))
    off_paint = g.ramp(field, 0.72 - 0.2 * bare, 0.735 - 0.2 * bare)
    color = g.mix(color, g.tint(rb_c, "#dcb8a2", 1.15), off_paint)
    rough = g.mix(rough, 0.92, off_paint)
    height = g.mix(height, g.mul(rb_h, 0.4), off_paint)
    # A pale chalky rim where the paint is lifting.
    rim = g.mul(g.ramp(field, 0.69 - 0.2 * bare, 0.72 - 0.2 * bare), g.inv(off_paint))
    color = g.mix(color, srgb("#d2c9b6"), g.mul(rim, 0.55))

    # Stains: drips from the roof line and from the paint line, soot high up, splash and grime at the floor.
    stain = g.most(drips(g, 3.6, 2.4, seed + 7, 0.85), g.mul(drips(g, split, 1.0, seed + 8), 0.5),
                   g.mul(g.ramp(g.z, 2.9, 3.75), 0.45), g.mul(g.ramp(g.z, 0.5, 0.0), g.ramp(g.noise(2.0, 6, 0.6, seed), 0.3, 0.65)),
                   g.mul(g.ramp(g.noise(0.7, 6, 0.65, seed + 9), 0.55, 0.8), 0.4))
    color = g.mix(color, g.tint(color, "#6f5c43", 0.95), g.mul(stain, 0.8))
    return g.finish(color, rough, height, strength=1.0, distance=0.028)


def cladding(name, rust=0.5, seed=0.0, tint="#7f8a86"):
    """Corrugated sheet: old grey-green paint giving way to rust in vertical runs."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    g = Graph(name)
    a_c, a_r, a_h = g.surface("corrugated_iron_02", 1.7)
    r_c, r_r, _ = g.surface("rusty_corrugated_iron", 1.7)
    runs = g.noise(1.4, 7, 0.65, seed, (2.2, 2.2, 0.35))
    mask = g.ramp(runs, 0.66 - 0.3 * rust, 0.74 - 0.28 * rust)
    color = g.mix(g.tint(a_c, tint, 1.5), g.tint(r_c, "#e0a080", 1.25), mask)
    color = g.mix(color, g.tint(color, "#4a3f33"), g.mul(g.ramp(g.noise(0.6, 5, 0.6, seed + 2), 0.4, 0.75), 0.7))
    return g.finish(color, g.mix(0.45, 0.88, mask), a_h, metal=g.mul(g.inv(mask), 0.55), strength=1.0, distance=0.05)


def old_concrete(name, tile=2.4, seed=0.0, value=1.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    g = Graph(name)
    a_c, a_r, a_h = g.surface("dirty_concrete", tile, (seed, seed * 0.5, 0))
    b_c, _, b_h = g.surface("concrete_wall_006", 2.6, (0, seed, 0))
    m = g.ramp(g.noise(0.8, 5, 0.6, seed), 0.35, 0.7)
    color = g.mix(g.tint(a_c, "#c4beb2", value), g.tint(b_c, "#d6cfc2", 1.5 * value), m)
    stain = g.most(drips(g, 3.7, 3.0, seed + 1), g.mul(g.ramp(g.z, 0.5, 0.0), 0.8))
    color = g.mix(color, g.tint(color, "#4d4132", 0.9), g.mul(stain, 0.9))
    return g.finish(color, 0.86, g.mix(a_h, b_h, m), strength=0.8, distance=0.02)


def workshop_floor(name, car=None):
    """Power-floated concrete after forty years of cars: joints, cracks, oil, tyre marks, polish and puddles."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    g = Graph(name)
    a_c, a_r, a_h = g.surface("concrete_floor_worn_001", 3.4)
    b_c, b_r, b_h = g.surface("dirty_concrete", 3.1, (0.4, 0.2, 0))
    d_c, d_r, d_h = g.surface("concrete_floor_damaged_01", 4.2, (0.1, 0.7, 0))
    m1 = g.ramp(g.noise(0.42, 6, 0.6, 1), 0.38, 0.62)
    m2 = g.ramp(g.noise(0.3, 7, 0.65, 4), 0.5, 0.66)
    color = g.mix(g.tint(a_c, "#d9d2c6", 1.25), g.tint(b_c, "#bdb4a4", 0.66), m1)
    color = g.mix(color, g.tint(d_c, "#d8cbb8", 1.25), g.mul(m2, 0.8))
    height = g.mix(g.mix(a_h, b_h, m1), d_h, m2)

    # Sawn joints on a 2.4 x 2.5 m grid, filled with dirt.
    def joint(axis, pitch, shift):
        t = g.math("ABSOLUTE", g.math("SUBTRACT", g.math("FRACT", g.add(g.mul(axis, 1 / pitch), shift)), 0.5))
        wob = g.mul(g.math("SUBTRACT", g.noise(14, 3, 0.5, 9), 0.5), 0.002)
        return g.ramp(g.add(t, wob), 0.4955, 0.4975)
    joints = g.most(joint(g.x, 2.5, 0.1), joint(g.y, 2.4, 0.0))
    # Hairline cracks: thin contour lines of a warped noise.
    c = g.math("ABSOLUTE", g.math("SUBTRACT", g.noise(0.55, 7, 0.72, 13), 0.5))
    cracks = g.mul(g.ramp(c, 0.0035, 0.0008), g.ramp(g.noise(0.35, 2, 0.5, 21), 0.46, 0.6))
    lines = g.most(joints, cracks)
    color = g.mix(color, (0.012, 0.01, 0.008, 1), g.mul(lines, 0.9))
    height = g.math("SUBTRACT", height, g.mul(lines, 0.8))

    # Oil: broad soak, spots, and a trail of drops.
    soak = g.ramp(g.noise(0.6, 8, 0.66, 31), 0.48, 0.66)
    spots = g.ramp(g.noise(3.1, 4, 0.55, 37), 0.645, 0.7)
    grime = g.most(g.mul(soak, 0.95), spots)
    if car:
        # Two rubber tracks running from the door to where the car stands.
        import math
        ca, sa = math.cos(math.radians(car["rz"])), math.sin(math.radians(car["rz"]))
        dx, dy = g.math("SUBTRACT", g.x, car["x"]), g.math("SUBTRACT", g.y, car["y"])
        u = g.add(g.mul(dx, ca), g.mul(dy, sa))
        v = g.add(g.mul(dx, -sa), g.mul(dy, ca))
        bend = g.mul(g.math("POWER", g.math("MAXIMUM", g.math("SUBTRACT", g.mul(v, -1.0), 1.5), 0.0), 2.0), -0.028)
        t = g.math("ABSOLUTE", g.math("SUBTRACT", g.math("ABSOLUTE", g.add(u, bend)), 0.76))
        track = g.mul(g.ramp(t, 0.12, 0.085), g.ramp(g.noise(5, 5, 0.6, 41), 0.3, 0.62))
        grime = g.most(grime, g.mul(g.mul(track, g.ramp(v, 1.0, -1.0)), 0.62))
    color = g.mix(color, g.tint(color, "#2a211a", 0.7), grime)

    # Sheen: foot traffic polishes it, dust and damage dull it, oil and water shine.
    rough = g.add(0.2, g.mul(g.noise(1.3, 7, 0.65, 51), 0.42))
    rough = g.mix(rough, 0.78, g.mul(m2, 0.7))
    rough = g.mix(rough, 0.3, g.mul(grime, 0.55))
    wet = g.ramp(g.noise(0.62, 2.5, 0.45, 63), 0.6, 0.74)
    halo = g.ramp(g.noise(0.62, 4, 0.5, 63), 0.52, 0.66)
    color = g.mix(color, g.tint(color, "#7d766b"), halo)
    rough = g.mix(rough, 0.05, g.math("POWER", wet, 0.6))
    height = g.mul(height, g.inv(wet))
    return g.finish(color, rough, height, strength=0.55, distance=0.015)


def checker_plate(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    g = Graph(name)
    c, r, h = g.surface("metal_plate", 0.75)
    worn = g.ramp(g.noise(1.6, 6, 0.6, 3), 0.4, 0.7)
    color = g.mix(g.tint(g.mix(c, (0.3, 0.29, 0.27, 1), 0.5), "#b8afa2", 1.3), g.tint(c, "#c09070", 1.6), g.inv(worn))
    return g.finish(color, g.mix(0.62, 0.34, worn), h, metal=0.75, strength=1.0, distance=0.012)
