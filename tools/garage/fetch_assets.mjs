// Downloads the Poly Haven assets listed in assets.json into tools/garage/cache (gitignored).
// Safe to re-run: files already on disk are skipped.
import { mkdirSync, existsSync, writeFileSync, readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const cache = join(here, "cache");
const list = JSON.parse(readFileSync(join(here, "assets.json"), "utf8"));
const api = (path) => fetch(`https://api.polyhaven.com/${path}`).then((r) => r.json());

async function save(url, file, size) {
  if (existsSync(file) && (!size || statSync(file).size === size)) return 0;
  mkdirSync(dirname(file), { recursive: true });
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${url}`);
  const data = Buffer.from(await res.arrayBuffer());
  writeFileSync(file, data);
  return data.length;
}

const jobs = [];
for (const [res, ids] of Object.entries(list.models)) for (const id of ids) jobs.push(async () => {
  const files = await api(`files/${id}`);
  const entry = files.gltf?.[res]?.gltf ?? files.gltf?.["1k"]?.gltf;
  if (!entry) throw new Error(`no gltf for ${id}`);
  const dir = join(cache, "models", id);
  let bytes = await save(entry.url, join(dir, `${id}.gltf`), entry.size);
  // Published real-world size in mm, so the importer can catch files exported in the wrong unit.
  if (!existsSync(join(dir, "info.json"))) {
    const info = await api(`info/${id}`);
    writeFileSync(join(dir, "info.json"), JSON.stringify({ dimensions: info.dimensions, polycount: info.polycount }));
  }
  for (const [rel, inc] of Object.entries(entry.include ?? {})) bytes += await save(inc.url, join(dir, rel), inc.size);
  return bytes;
});
for (const [res, ids] of Object.entries(list.textures)) for (const id of ids) jobs.push(async () => {
  const files = await api(`files/${id}`);
  const dir = join(cache, "textures", id);
  let bytes = 0;
  for (const [map, name] of [["Diffuse", "diff"], ["nor_gl", "nor"], ["Rough", "rough"], ["Displacement", "disp"]]) {
    const f = files[map]?.[res]?.jpg ?? files[map]?.[res]?.png;
    if (f) bytes += await save(f.url, join(dir, `${name}.${f.url.split(".").pop()}`), f.size);
  }
  return bytes;
});
for (const [res, ids] of Object.entries(list.hdris)) for (const id of ids) jobs.push(async () => {
  const files = await api(`files/${id}`);
  const f = files.hdri?.[res]?.hdr;
  return save(f.url, join(cache, "hdris", `${id}.hdr`), f.size);
});

let done = 0, total = 0, failed = [];
const workers = Array.from({ length: 8 }, async () => {
  while (jobs.length) {
    const job = jobs.shift();
    try { total += await job(); } catch (e) { failed.push(e.message); }
    done++;
  }
});
await Promise.all(workers);
console.log(`fetched ${done} assets, ${(total / 1e6).toFixed(1)} MB new`, failed.length ? `\nFAILED:\n${failed.join("\n")}` : "");
