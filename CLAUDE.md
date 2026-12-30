# aaronouyang-site

Next.js (App Router) personal site. `npm run dev`, `npm run build`, `npm run lint`, `npm test`.

`DESIGN.md` and `PRODUCT.md` describe the look on `main` (serif monograph). On this branch the look is the garage: tokens in `app/globals.css`, the garage interface in `app/garage/garage.css`.

## 3D scene work (tools/garage)

The home page is a 3D garage built in Blender and shown with Three.js. These rules come from what has worked; add to them when something is corrected.

- **Headless only.** Run Blender as `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/garage/<step>.py -- <args>`. Never edit a `.blend` by hand, and never touch a Blender window the user has open. Every step is a script that can be rerun.
- **Units are metres.** +Y is into the garage, +X is right, Z is up. The floor is z = 0. Asset origins sit at the base centre.
- **Numbers before geometry.** Room sizes, prop positions, cameras and light levels live in `tools/garage/plan.py`; each code-built part keeps its own numbers in the `SPEC` dict at the top of `tools/garage/props/<part>.py`. Change the number, not a literal further down.
- **One part per builder.** Parts in `tools/garage/props/` follow the contract in its README and are checked alone with `part_preview.py` before the whole scene is rebuilt.
- **Order of work:** space, then models, then textures and grime, then light, then bake. Check a grey (clay) render before spending time on materials.
- **Look at every build.** After any change, render the same camera as `tools/garage/ref/concept_day.png` (the current daylight look; `concept.png` was the earlier night version) and compare side by side. Preview renders go to `tools/garage/work/` (gitignored).
- **Measure, don't eyeball.** Report bounding sizes, triangle counts and gaps (anything resting on a surface must have a 0 mm gap) as numbers.
- **The builder does not grade its own work.** A fresh agent that has seen nothing else gets the render and the reference and returns at most 5 problems, each with a fix stated in numbers. At most 3 fix rounds per part, then stop and report.
- **Ruler vs sculpt.** Anything measurable (benches, trusses, tripods, a 3D printer) is built in code. Anything organic comes from a scanned asset; do not sculpt in code.
- **Assets:** scanned props and surface textures are CC0 from Poly Haven, listed in `tools/garage/assets.json` and fetched by `node tools/garage/fetch_assets.mjs` into `tools/garage/cache/` (gitignored). Generated images use `tools/garage/gen_image.mjs` (needs `OPENROUTER_API_KEY` in `.env.local`); never send the owner's name or personal details in a prompt, and that includes screenshots: hide the site interface before using one as an input image.
- **Everything is re-baked.** Source materials are only inputs: the web build uses baked atlases (colour, roughness/metal, light), so node complexity is free but texel density is not.
- **Light and render are Cycles**, both previews and bakes. Mood lives in `SUN`, `LIGHT` and `SKYLIGHTS` in `plan.py`; wall, floor and cladding materials are layered in `surfaces.py`. The sun is the key; keep fills low, because contrast is the look.
- **Live in the browser, not baked:** sun shafts (`app/garage/engine/haze.ts`), dust, bloom, grade. The haze works out its beams from the skylight positions the bake writes to the manifest, so it always matches the baked light.
- **Speed is part of the look.** The picture is drawn by `app/garage/engine/picture.ts`: one full-size buffer, one full-size pass, everything soft at a fixed low resolution. Add effects to the final pass or a small buffer, never as another full-size pass. Budget at 3184x2046 on an M4 Pro: 4 ms of GPU time a frame, about 250 MB of textures, no main-thread block over 50 ms while loading.
- **Open light, sharpen after.** The garage opens on `tex/draft` (about 2.6 MB with the models) and swaps in the full atlases once the visitor is inside, one upload at a time (`refine` in `engine/index.ts`). Anything new must fit that: only what the first picture needs may block opening. `app/garage/manifest.json` is written by `pack.mjs`; commit it with `public/garage`.
- **Commit before any big rebuild.**

## Lessons

- Next's dev server can panic on a stale Turbopack cache ("Failed to write app endpoint"); delete `.next/dev`.
- Mesh compression (meshopt) re-centres and rescales mesh nodes. Take positions and pivots from separate empties, never from a mesh node.
- `scene.environment` in Three.js lights every material, not only reflective ones; assign `envMap` per material when that is not wanted.
- An environment map on a lightmapped material adds diffuse light a second time and flattens the scene. Baked surfaces use it for reflections only (`bakedSurface` in `app/garage/engine/index.ts`).
- Blender lights with a radius are visible to cameras as tiny, enormously bright shapes. Hide them (`visible_camera = False`) and clamp the reflection probe, or every reflection turns the colour of the lamps.
- The probe panorama needs a +90 degree yaw in Three.js. If puddles reflect the street instead of the room, this is why.
- Poly Haven models: some are exported in the wrong unit (corrected on import against the published size), most have overlapping UVs (the bake detects this and unwraps), and several are sets of objects in one mesh that must be cut apart.
- The glTF exporter embeds every image a material references, used or not. The bake exports with `export_image_format="NONE"`; the site loads the atlases by name.
- Flat metal in a night scene looks dead until it has something to reflect; a wet floor is only convincing once the probe is box-projected.
- Judge brightness from numbers, not the preview: the first lighting pass was about a third as bright and far cooler than the concept, and only a side-by-side pixel comparison showed it.
- Black blocks on screen mean one invalid (NaN) pixel reached the bloom blur. The cause was `pow()` of a value that multisampling had extrapolated just below zero at an edge; it only showed as blocks on some GPUs. Clamp before `pow`, never call `smoothstep` with its edges reversed, and keep the sanitize pass ahead of bloom. To check, render the raw scene to a float target while moving the camera and count non-finite pixels.
- Cycles ignores its denoiser when baking. `denoise()` in `bake.py` runs each light map through the compositor's instead; without it, walls come out speckled.
- On a Retina screen the cost is how often each pixel is visited, not triangles or texture reads: the scene took 3.7 ms of a 12.9 ms frame, six full-screen effect passes took the rest.
- To time the GPU, draw many times and then read a pixel back from the target that was drawn. Reading the screen after drawing to a buffer measures nothing.
- `UnrealBloomPass` multiplies its strength by a hidden 3.
- Shaders compiled for the screen are not the ones used for a buffer. Set the render target before `compileAsync`, or everything compiles again on the first frame.
- Shrinking a baked map brings neighbouring pieces closer: fill the gaps first, average exactly 2x2, and keep anisotropy at 8 (a lower setting reads smaller copies, which bleed). Dark hairlines on floor joins are this.
- `KTX2Loader` remembers a failed download of its own code for ever; retry with a new loader (`textures.ts`).
- Light maps store the square root of the light. Shadows need the 8 bits more than highlights do.
- The covered car is a 2006 BMW Z4 M Roadster, roof up, covered to the floor with nothing built underneath (the owner's choice). Shapes under cloth are measured from a dimension drawing and checked by laying an orthographic render over it. Cut the sheet about 30 cm longer than the car's girth so the spare pools outward on the floor (what the owner wants; never tucked under). A solid flared base (`skirt`) in the collision shape is what sends it outward, and `to_floor` eases the last 16 cm before the edge down flat so nothing gapes. The edge must stay above the floor tape (2 mm). Elastic hems pull the sheet off or tuck it under. The settled result is sensitive: 3.5 cm quads work, 2.6 cm crumpled into a heap, high friction (40) stops it sliding. Try variants side by side and pick.
- White specks in dark creases are thin triangles reading the atlas in the wrong place: past their own edge (cured by `centroid` on the UVs) or from its smallest copy (no mipmaps on the cover's light map). Both cures are needed.
- A straight line, dark or bright, along a wall joint or a wall foot is a hidden edge face of a tile baked beside the visible one. `cull_unseen` in `bake.py` drops those faces; new wall or floor tiles need their name in its list.
- `_rest` puts an object's lowest point on the surface. Anything with a part that hangs lower than its base (the vice's handle) needs its base picked out.
- Props placed with a tilt need something to lean on, and a stack's height is measured, not guessed: check lowest z and overlaps in the built scene (a 12 degree tilt left one tyre 14 cm in the air).
- Image models copy the layout of any finished example they are shown. For exact proportions give them only a scaled guide to trace, and draw figures and dimension lines in code (`blueprint.mjs`). The blueprint letters its project list from `app/content.ts`: when that changes, run `blueprint.mjs`, `build_scene.py`, `bake.py -- --samples 256 --groups hero_projects` and `pack.mjs`.
- Join objects only after applying their transforms, or object-space textures shift with whichever object the others are joined to.
- Each object gets a square in the atlas, so split long walls and floors into roughly square pieces or most of the texture is wasted.
- Foggy picture? Turn the haze off first. If it is still foggy it is bloom from the glass (`pane_sun` strength), not haze.
- A bright line along an edge is usually texture bleed, not light getting in: a lit neighbour in the atlas sits closer than the bake margin. Zoom in with a narrow camera and switch off light, reflections, wall and floor one at a time before changing the scene.
- Little squares in shiny surfaces are WebP blocks in the normal map. Floor and wall normals are packed near-lossless for this reason.

## Site rules

- The browser's Back button closes one step at a time in the garage. Each opened step is a history entry (`historyMark` in `GarageExperience.tsx`); what the garage opened on is not a step, so Back from there returns to the page before.
- Pictures that load eagerly, and plain `<img>` in a post, are fetched ahead by every page that links there. Keep them lazy; posts go through `app/writing/PostBody.tsx`, which also sizes them.
- Only the fonts every page draws at once are preloaded (`app/layout.tsx`). Bold and italic are separate families: `--font-body-bold`, `--font-body-italic`.
- A page that sets its own `openGraph` loses the site-wide share picture and must name it again.
- The share picture (`app/opengraph-image.jpg`) is a screenshot of the garage. Retake it when the look changes.
- Before a launch: `npm audit --omit=dev` must be clean (Next.js has had critical holes in its image handling), and the garage must open in Safari's engine as well as Chrome's. A headless WebKit runs every page at about 7 frames a second; that is the test setup, not the site.
- Server code that reads files must spell out the folder (`join(process.cwd(), "public", "images", ...)`), or the whole of `public` is shipped with it.
