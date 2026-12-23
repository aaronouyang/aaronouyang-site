// Packs the bake output (tools/garage/work/out) into public/garage for the site:
// PNG atlases -> WebP, garage.glb -> meshopt-compressed, manifest copied.
import { execFileSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readdirSync, rmSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, "work", "out");
const dst = join(here, "..", "..", "public", "garage");
rmSync(join(dst, "tex"), { recursive: true, force: true });
mkdirSync(join(dst, "tex", "half"), { recursive: true });

let bytes = 0;
for (const file of readdirSync(src).filter((f) => f.endsWith(".png"))) {
  const kind = file.replace(/\.png$/, "").split("_").pop();
  // Light maps hold smooth gradients in the darks, where lossy blocks show first.
  const quality = kind === "light" ? 92 : kind === "color" ? 84 : kind === "normal" ? 88 : 80;
  const out = join(dst, "tex", file.replace(/\.png$/, ".webp"));
  const image = sharp(join(src, file));
  const { width } = await image.metadata();
  // Lossy blocks in a relief map appear as little squares in anything shiny, so the glossy surfaces get near-lossless.
  const glossy = /^(floor|shell)_normal/.test(file);
  const relief = { nearLossless: true, quality: file.startsWith("floor") ? 60 : 20, effort: 6 };
  await image.clone().webp(glossy ? relief : { quality, effort: 5, smartSubsample: kind !== "light" }).toFile(out);
  // Half-size copies for phones and low-memory machines.
  await image.clone().resize(Math.round(width / 2)).webp(glossy ? relief : { quality, effort: 5 }).toFile(join(dst, "tex", "half", file.replace(/\.png$/, ".webp")));
  bytes += statSync(out).size;
}
execFileSync("npx", ["--yes", "@gltf-transform/cli@4.5.1", "meshopt", join(src, "garage.glb"), join(dst, "garage.glb")], { stdio: "ignore" });
copyFileSync(join(src, "manifest.json"), join(dst, "manifest.json"));
if (existsSync(join(src, "probe.hdr"))) copyFileSync(join(src, "probe.hdr"), join(dst, "probe.hdr"));
console.log(`textures ${(bytes / 1e6).toFixed(1)} MB, geometry ${(statSync(join(dst, "garage.glb")).size / 1e6).toFixed(1)} MB -> public/garage`);
