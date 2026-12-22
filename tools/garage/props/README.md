# Code-built parts

Each file here builds one area of the garage and is loaded by `build_scene.py` (`PARTS` maps part name to the grey stand-ins it replaces).

## Contract

```python
# tools/garage/props/<part>.py
SPEC = {...}          # every size and position used below, in metres, so fixes are one number

def build():
    """Create the part in world coordinates. Return the list of objects created."""
```

- World frame: metres, +Y into the garage, +X right, Z up, floor at z = 0. Left wall inner face is x = -4.5, right wall x = +4.5, back wall y = 12.0. Read `plan.py` for the room and what already stands where.
- Use `kit.py` only (read it first): `kit.box / cyl / prism / ring / sphere / torus` for geometry, `kit.textured`, `kit.painted`, `kit.flat` for materials, `kit.asset(id, loc, rz, ...)` for scanned Poly Haven props (ids are the folder names in `cache/models/`, each with an `info.json` giving its real size in mm), `kit.rest_on(obj, z)`, `kit.size(obj)`, `kit.tag(obj, group=..., hotspot=...)`, and the light helpers.
- Do not edit `kit.py`, `plan.py`, `build_scene.py` or another part's file. If the toolkit is missing something, work around it locally and say so in your report.
- Scanned assets arrive in an unknown facing. Render, look, then set `rz`.
- **Tags.** `group` names the bake atlas. Give the things a visitor clicks their own group and a `hotspot` id; give everything else the area group.
- **Emitters.** Anything that glows gets a `kit.flat(name, colour, emit=strength)` material and a real light from `kit.area_light / point_light / spot_light` placed next to it, named after the part.
- **Screens and sheets.** Anything that will show site content at runtime is its own flat quad with UVs covering 0..1 (use `lib.quad_uv` from `tools/blender/lib.py` via `kit.lib.quad_uv`), named `screen_<name>` or `sheet_<name>`, sitting 2 mm proud of the surface behind it.
- Bevel hard edges on anything near the camera (`bevel=0.004` to `0.01`). Nothing floats: resting gaps are 0 mm. Nothing interpenetrates visibly.

## Loop

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/garage/part_preview.py -- \
  --part <part> --views "a=x,y,z>tx,ty,tz@lens;b=..." [--samples 32] [--clay]
```

Images are written to `tools/garage/work/part_<part>_<view>.jpg`. Open them. Compare against `tools/garage/ref/concept.png` (the target look) for the same area. Fix by changing numbers. Stop after 3 fix rounds and report what is still wrong.

## Report back

Sizes you measured, triangle count, the name of each hotspot object with a suggested close-up camera position and look-at point, any light names and powers, and what you would still fix.
