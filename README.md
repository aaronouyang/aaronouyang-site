# Personal Website — aaronouyang.xyz

This repository contains the source code for my personal portfolio site, built with Next.js and deployed on Vercel. The site serves as a central space for my projects, writing, and ongoing work in software engineering, AI tooling, and creative development.

## Overview

The goal of this site is to act as a living portfolio, highlighting both technical systems (such as AI-driven applications and web platforms) and experimental creative work.

## Tech Stack

- Next.js (App Router)
- React + TypeScript
- Tailwind CSS
- Vercel hosting and deployment

## The garage

The home page opens as a 3D garage: each section of the site is an object in it (the covered car is About, the blueprint is Projects, the books are Writing, the televisions are Videos, the printer is 3D, the notice board is Links). It mounts over the regular page, which stays in the HTML as the plain version, and is all that phones and tablets ever get. It is also what visitors get with reduced motion on, without WebGL, or after choosing "plain site".

- `app/garage/` is the experience: `GarageExperience.tsx` (menu, labels, job-card panels, mode switching) and `engine/` (Three.js viewer for the baked scene, plus live sun shafts and dust).
- `app/content.ts` is the shared copy for the plain pages and the panels.
- The two versions never link into each other. The only crossings are "plain site" (top left in the garage) and the garage button (top right on plain pages); `app/mode.ts` remembers the choice. Crossing keeps your place in both directions (projects to projects, an open post to its page); `app/garage/places.ts` is the one map of which page matches which spot. Anything on this site that a card links to opens inside the garage: posts and the OLED checker open in the card, and links to other sections move to that object.
- `/?at=projects` (or `about`, `writing`, `videos`, `three`, `contact` for Links) opens on that object. `/?plain` and `/?garage` force a mode.
- The scene is built and baked in Blender, headless, from `tools/garage/` (see `CLAUDE.md` for the rules):
  1. `node tools/garage/fetch_assets.mjs` downloads the CC0 Poly Haven props and textures listed in `assets.json`.
  2. `Blender -b --factory-startup -P tools/garage/build_scene.py -- --render hero` builds `work/garage.blend` and a check render.
  3. `Blender -b --factory-startup -P tools/garage/bake.py -- --samples 256` bakes colour, roughness/metal and path-traced light into atlases.
  4. `node tools/garage/pack.mjs` compresses everything into `public/garage/`. It needs the Khronos `ktx` tool (KTX-Software 4.4 from github.com/KhronosGroup/KTX-Software/releases): put its `bin` and `lib` in `tools/garage/cache/ktx/`, or point the `KTX` variable at the program.
- The blueprint in `tools/garage/textures/` was generated with `tools/garage/gen_image.mjs`. Lettering fonts are under the SIL Open Font License.
- In development, `window.__garage` exposes the scene and camera for tuning.
