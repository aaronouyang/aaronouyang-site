// Packs the bake output (tools/garage/work/out) into public/garage for the site, in the form that is
// cheapest for the visitor's graphics card:
//   colour        -> KTX2: stays compressed in graphics memory, an eighth of the size
//   light         -> WebP, no larger than LIGHT_MAX (light is smooth)
//   rough + metal -> WebP, red and green only; relief likewise (the third axis is worked out in the shader)
//   probe.hdr     -> WebP holding the square root of the light
//   garage.glb    -> fewer triangles where the shape does not change, then meshopt, then gzip (models.bin)
// Every atlas is written twice: small in tex/draft, which is all the visitor waits for, and in full in tex/,
// which the page swaps in once they are inside.
// Colour needs the Khronos `ktx` tool; see README.md for where to get it.
import { gzipSync } from "node:zlib";
import { execFile, execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import sharp from "sharp";

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, "work", "out");
const dst = join(here, "..", "..", "public", "garage");
const tex = join(dst, "tex");
const ktx = process.env.KTX ?? join(here, "cache", "ktx", "bin", "ktx");
if (!existsSync(ktx)) throw new Error(`The ktx tool is missing (${ktx}). See "Packing" in tools/garage/README.md.`);

const LIGHT_MAX = { floor: 2048, shell: 2048 };
const LIGHT_MAX_OTHER = 1024;
const UNLIT = 8; // out of 255, in the square-root scale of the light maps
const COLOR_QUALITY = { shell: 255, floor: 128 }; // 1 to 255; the walls are seen closest
/** Kept as WebP: fine print the card-friendly format smudges. */
const COLOR_SHARP = new Set(process.env.SHARP?.split(",") ?? ["hero_projects", "hero_contact"]);
const PROBE_RANGE = 6; // the bake clamps the panorama here (PROBE_MAX in bake.py)
/** How far simplifying may move a surface, as a share of the mesh's own size. */
const MODEL_ERROR = process.env.MODEL_ERROR ?? "0.0005";

rmSync(tex, { recursive: true, force: true });
mkdirSync(join(tex, "draft"), { recursive: true });
const manifest = JSON.parse(readFileSync(join(src, "manifest.json"), "utf8"));
const png = (group, kind) => join(src, `${group}_${kind}.png`);
const webp = (group, kind) => join(tex, `${group}_${kind}.webp`);
// Lossy blocks in a relief map appear as little squares in anything shiny, so the glossy surfaces get near-lossless.
const RELIEF = { floor: { nearLossless: true, quality: 60, effort: 6 }, shell: { nearLossless: true, quality: 20, effort: 6 } };
/** Largest draft of each kind. Colour and light carry the picture; the rest only shapes the shine. */
const DRAFT = { color: 1024, light: 1024, orm: 512, normal: 512 };
const DRAFT_LARGE = { color: 2048, light: 1024, orm: 1024, normal: 512 }; // walls and floor
const draft = (group, kind, level, quality) => level.webp(group === "floor" && kind === "normal" ? RELIEF.floor : { quality, effort: 6, smartSubsample: kind !== "light" }).toFile(join(tex, "draft", `${group}_${kind}.webp`));

const pixels = async (file) => {
  const { data, info } = await sharp(file).removeAlpha().raw().toBuffer({ resolveWithObject: true });
  if (info.channels !== 3 || info.width !== info.height) throw new Error(`${file}: expected a square picture with three channels`);
  return { px: data, w: info.width };
};

/**
 * An atlas with the empty space between its pieces filled from their edges. The bake only pads a few
 * pixels; shrunken copies reach further, and whatever is there shows up as a dark line along the join.
 * The colour atlas says what is empty: it is the only one that is exactly black there.
 */
async function filled(group, kind, color, max = Infinity) {
  const levels = await pyramid(group, kind, color);
  return levels.find((level) => level.w <= max);
}
/** The same at every size, largest first. */
async function pyramid(group, kind, color) {
  const top = kind === "color" ? { px: Buffer.from(color.px), w: color.w } : await pixels(png(group, kind));
  const ratio = color.w / top.w;
  top.on = new Uint8Array(top.w * top.w);
  for (let y = 0; y < top.w; y++) for (let x = 0; x < top.w; x++) {
    const i = (y * ratio * color.w + x * ratio) * 3;
    if (color.px[i] || color.px[i + 1] || color.px[i + 2]) top.on[y * top.w + x] = 1;
  }
  // The hidden sides of the floor slabs sit right beside their tops in the atlas and get no light at all.
  // Count them as empty, or they darken the joins between slabs.
  if (kind === "light" && group === "floor") {
    for (let i = 0; i < top.on.length; i++) if (Math.max(top.px[i * 3], top.px[i * 3 + 1], top.px[i * 3 + 2]) < UNLIT) top.on[i] = 0;
  }
  // The denoiser mixed some of the black beyond into the outer pixels of each piece's padding, so drop those.
  for (let ring = 0; kind === "light" && ring < 3; ring++) {
    const { w } = top, was = top.on.slice();
    for (let y = 1; y < w - 1; y++) for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      if (was[i] && !(was[i - 1] && was[i + 1] && was[i - w] && was[i + w])) top.on[i] = 0;
    }
  }
  // Down: average only what is there. Up: fill the holes from the level below.
  const levels = [top];
  while (levels.at(-1).w > 1) {
    const { px, w, on } = levels.at(-1);
    const half = w >> 1, next = { px: Buffer.alloc(half * half * 3), w: half, on: new Uint8Array(half * half) };
    for (let y = 0; y < half; y++) for (let x = 0; x < half; x++) {
      let r = 0, g = 0, b = 0, n = 0;
      const at = y * 2 * w + x * 2;
      for (const i of [at, at + 1, at + w, at + w + 1]) if (on[i]) { r += px[i * 3]; g += px[i * 3 + 1]; b += px[i * 3 + 2]; n++; }
      if (!n) continue;
      const o = y * half + x;
      next.on[o] = 1;
      next.px[o * 3] = r / n; next.px[o * 3 + 1] = g / n; next.px[o * 3 + 2] = b / n;
    }
    levels.push(next);
  }
  for (let k = levels.length - 2; k >= 0; k--) {
    const { px, w, on } = levels[k], below = levels[k + 1];
    for (let y = 0; y < w; y++) for (let x = 0; x < w; x++) {
      if (on[y * w + x]) continue;
      const from = ((y >> 1) * below.w + (x >> 1)) * 3;
      below.px.copy(px, (y * w + x) * 3, from, from + 3);
    }
  }
  // A smaller copy is one of those averages: unlike a smooth resize, it never reaches over to the next piece.
  return levels;
}
const picture = ({ px, w }) => sharp(px, { raw: { width: w, height: w, channels: 3 } });

/** Two channels of a picture, in red and green, with blue left empty. */
function pair({ px, w }, first, second) {
  for (let i = 0; i < px.length; i += 3) {
    const a = px[i + first], b = px[i + second];
    px[i] = a;
    px[i + 1] = b;
    px[i + 2] = 128;
  }
  return picture({ px, w });
}

async function pack(group) {
  const entry = manifest.groups[group];
  const color = await pixels(png(group, "color"));
  const small = (levels, kind) => {
    const { px, w } = levels.find((level) => level.w <= Math.min(levels[0].w / 2, (group === "floor" || group === "shell" ? DRAFT_LARGE : DRAFT)[kind]));
    return { px: Buffer.from(px), w };
  };
  const drafts = [
    draft(group, "color", picture(small(await pyramid(group, "color", color), "color")), 78),
    draft(group, "light", picture(small(await pyramid(group, "light", color), "light")), 86),
    draft(group, "orm", pair(small(await pyramid(group, "orm", color), "orm"), 1, 2), 72),
    entry.normal && draft(group, "normal", pair(small(await pyramid(group, "normal", color), "normal"), 0, 1), 80),
  ];
  const whole = picture(await filled(group, "color", color));
  entry.color = COLOR_SHARP.has(group) ? "webp" : "ktx2";
  if (entry.color === "webp") await whole.webp({ quality: 86, effort: 5, smartSubsample: true }).toFile(webp(group, "color"));
  else {
    const file = join(here, "work", `${group}_filled.png`);
    await whole.png({ compressionLevel: 1 }).toFile(file);
    await promisify(execFile)(ktx, ["create", "--format", "R8G8B8_SRGB", "--assign-tf", "srgb", "--assign-primaries", "bt709", "--generate-mipmap",
      "--encode", "basis-lz", "--clevel", "2", "--qlevel", String(COLOR_QUALITY[group] ?? 150), file, join(tex, `${group}_color.ktx2`)]);
    rmSync(file);
  }

  const light = await filled(group, "light", color, LIGHT_MAX[group] ?? LIGHT_MAX_OTHER);
  // Light maps hold smooth gradients in the darks, where lossy blocks show first.
  await picture(light).webp({ quality: 92, effort: 5 }).toFile(webp(group, "light"));

  await pair(await filled(group, "orm", color), 1, 2).webp({ quality: 82, effort: 5, smartSubsample: true }).toFile(webp(group, "orm"));

  if (entry.normal) {
    await pair(await filled(group, "normal", color), 0, 1).webp(RELIEF[group] ?? { quality: 88, effort: 5 }).toFile(webp(group, "normal"));
  }
  await Promise.all(drafts);
}

/** Radiance RGBE to 8-bit square root of the light. The browser squares it again. */
async function packProbe() {
  const file = readFileSync(join(src, "probe.hdr"));
  const at = file.indexOf("\n\n") + 2;
  const eol = file.indexOf("\n", at);
  const [, h, w] = file.subarray(at, eol).toString().match(/-Y (\d+) \+X (\d+)/).map(Number);
  const out = Buffer.alloc(w * h * 3);
  let p = eol + 1;
  for (let y = 0; y < h; y++) {
    if (file[p] !== 2 || file[p + 1] !== 2) throw new Error("probe.hdr is not run-length encoded as expected");
    p += 4;
    const line = Buffer.alloc(w * 4);
    for (let i = 0; i < w * 4; ) {
      const n = file[p++];
      if (n > 128) line.fill(file[p++], i, (i += n - 128));
      else { file.copy(line, i, p, p + n); p += n; i += n; }
    }
    for (let x = 0; x < w; x++) {
      const scale = 2 ** (line[x + w * 3] - 136);
      for (let c = 0; c < 3; c++) out[(y * w + x) * 3 + c] = Math.round(255 * Math.sqrt(Math.min(1, (line[x + w * c] * scale) / PROBE_RANGE)));
    }
  }
  await sharp(out, { raw: { width: w, height: h, channels: 3 } }).webp({ quality: 90, effort: 6, smartSubsample: true }).toFile(join(dst, "probe.webp"));
}

function packModels() {
  const cli = (...args) => execFileSync("npx", ["--yes", "@gltf-transform/cli@4.5.1", ...args], { stdio: "ignore" });
  const lighter = join(here, "work", "garage_simplified.glb");
  // Vertex colours come along from the scanned assets and nothing uses them.
  const glb = readFileSync(join(src, "garage.glb"));
  const end = 20 + glb.readUInt32LE(12);
  const json = JSON.parse(glb.subarray(20, end).toString());
  for (const mesh of json.meshes) for (const part of mesh.primitives) for (const name of Object.keys(part.attributes)) if (name.startsWith("COLOR_")) delete part.attributes[name];
  glb.fill(" ", 20, end); // same length, so the rest of the file stays where it is
  glb.write(JSON.stringify(json), 20);
  writeFileSync(lighter, glb);
  cli("prune", lighter, lighter, "--keep-attributes", "true", "--keep-leaves", "true");
  // Weld joins split corners so simplify can see across them.
  cli("weld", lighter, lighter);
  if (Number(MODEL_ERROR) > 0) cli("simplify", lighter, lighter, "--ratio", "0", "--error", MODEL_ERROR);
  const packed = join(here, "work", "garage_packed.glb");
  cli("meshopt", lighter, packed, "--level", "high", "--quantize-normal", "8");
  // Hosts do not compress .glb by themselves, and meshopt is made to be compressed again.
  writeFileSync(join(dst, "models.bin"), gzipSync(readFileSync(packed), { level: 9 }));
}

await Promise.all([...Object.keys(manifest.groups).map(pack), packProbe()]);
for (const old of ["probe.hdr", "garage.glb", "manifest.json"]) rmSync(join(dst, old), { force: true });
packModels();
manifest.probe_range = PROBE_RANGE;

// The unpacker for KTX2, served from here because it runs in a worker.
mkdirSync(join(dst, "basis"), { recursive: true });
const basis = join(here, "..", "..", "node_modules", "three", "examples", "jsm", "libs", "basis");
for (const file of ["basis_transcoder.js", "basis_transcoder.wasm"]) copyFileSync(join(basis, file), join(dst, "basis", file));

// Browsers may keep these files for good, so a new bake needs a new address.
const hash = createHash("sha1");
const inside = (dir) => readdirSync(dir).filter((f) => f.includes(".")).sort().map((f) => join(dir, f));
const files = [join(dst, "models.bin"), join(dst, "probe.webp"), ...inside(join(tex, "draft")), ...inside(tex)];
for (const file of files) hash.update(readFileSync(file));
manifest.version = hash.digest("hex").slice(0, 10);
// Part of the site's own code, so the page knows what to fetch without asking first.
writeFileSync(join(here, "..", "..", "app", "garage", "manifest.json"), `${JSON.stringify(manifest)}\n`);

const mb = (list) => (list.reduce((sum, f) => sum + statSync(f).size, 0) / 1e6).toFixed(2);
const drafts = inside(join(tex, "draft"));
console.log(`to open: models ${mb([files[0]])} + reflections ${mb([files[1]])} + drafts ${mb(drafts)} MB; then textures ${mb(inside(tex))} MB -> public/garage (${manifest.version})`);
