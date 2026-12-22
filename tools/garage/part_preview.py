"""Renders one code-built part inside the empty garage shell, for the build-and-look loop.

    Blender -b --factory-startup -P tools/garage/part_preview.py -- --part bench \
        --views "a=-1.6,2.6,1.7>-4.1,3.2,1.0@28;b=-2.5,4.6,1.4>-4.2,3.0,1.2@35" [--samples 32] [--clay]

Each view is name=camera xyz>look-at xyz@lens mm. Images land in tools/garage/work/part_<part>_<name>.jpg.
The shell and its lights are the real ones, plus a soft fill so dark corners stay readable.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import build_scene  # noqa: E402
import kit  # noqa: E402


def main():
    part = kit.arg("part")
    kit.reset()
    build_scene.materials()
    build_scene.shell()
    build_scene.structure()
    build_scene.custom_parts(only=[part])
    build_scene.lights()
    kit.area_light("preview_fill", (0, 5.5, 3.4), (6, 8), 900, "#fff1dc", rot=(0, 0, 0))
    kit.setup_cycles(samples=int(kit.arg("samples", 32)), res=(960, 600), exposure=float(kit.arg("exposure", 0.0)))
    kit.clay_override(bool(kit.arg("clay")))
    for spec in str(kit.arg("views")).split(";"):
        name, rest = spec.split("=")
        pos, rest = rest.split(">")
        target, lens = rest.split("@")
        cam = kit.camera(f"cam_{name}", [float(v) for v in pos.split(",")], [float(v) for v in target.split(",")],
                         float(lens))
        kit.render(f"part_{part}_{name}", cam.name)


main()
