# aaronouyang-site

Next.js (App Router) personal site. `npm run dev`, `npm run build`, `npm run lint`, `npm test`.

## 3D scene work (tools/garage)

The home page is a 3D garage built in Blender and shown with Three.js. These rules come from what has worked; add to them when something is corrected.

- **Headless only.** Run Blender as `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/garage/<step>.py -- <args>`. Never edit a `.blend` by hand, and never touch a Blender window the user has open. Every step is a script that can be rerun.
- **Units are metres.** +Y is into the garage, +X is right, Z is up. The floor is z = 0. Asset origins sit at the base centre.
- **Numbers before geometry.** Sizes and positions live in `tools/garage/plan.py`. Change the number there, not a literal in a build script.
- **Order of work:** space, then models, then textures and grime, then light, then bake. Check a grey (clay) render before spending time on materials.
- **Look at every build.** After any change, render the same camera as `tools/garage/ref/concept.png` and compare side by side. Preview renders go to `tools/garage/work/` (gitignored).
- **Measure, don't eyeball.** Report bounding sizes, triangle counts and gaps (anything resting on a surface must have a 0 mm gap) as numbers.
- **The builder does not grade its own work.** A fresh agent that has seen nothing else gets the render and the reference and returns at most 5 problems, each with a fix stated in numbers. At most 3 fix rounds per part, then stop and report.
- **Ruler vs sculpt.** Anything measurable (benches, trusses, tripods, a 3D printer) is built in code. Anything organic comes from a scanned asset; do not sculpt in code.
- **Assets:** scanned props and surface textures are CC0 from Poly Haven, listed in `tools/garage/assets.json` and fetched by `node tools/garage/fetch_assets.mjs` into `tools/garage/cache/` (gitignored). Generated images use `tools/garage/gen_image.mjs` (needs `OPENROUTER_API_KEY` in `.env.local`); never send the owner's name or personal details in a prompt.
- **Everything is re-baked.** Source materials are only inputs: the web build uses baked atlases (colour, roughness/metal, light), so node complexity is free but texel density is not.
- **Commit before any big rebuild.**

## Lessons

- Next's dev server can panic on a stale Turbopack cache ("Failed to write app endpoint"); delete `.next/dev`.
- Mesh compression (meshopt) re-centres and rescales mesh nodes. Take positions and pivots from separate empties, never from a mesh node.
- `scene.environment` in Three.js lights every material, not only reflective ones; assign `envMap` per material when that is not wanted.
