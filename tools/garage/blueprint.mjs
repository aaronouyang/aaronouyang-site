// Puts the blueprint on the bench together: the drawn car, the project table, and the dimensions.
//   node tools/garage/blueprint.mjs
// Works from ref/blueprint_drawing.png (the car, 7.76 mm to the pixel) and the paper of ref/blueprint_table.png,
// both 1248x832. The project list comes from app/content.ts: rerun this, then rebuild, when it changes.
// Writes textures/blueprint.png.
import sharp from "sharp";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { projects } from "../../app/content.ts";

const here = dirname(fileURLToPath(import.meta.url));
const drawing = join(here, "ref", "blueprint_drawing.png"), sheet = join(here, "ref", "blueprint_table.png");
const out = join(here, "textures", "blueprint.png");
const UP = 2; // sharper lettering
const TABLE_X = 936;
const INK = "#c9dcea";
// Edges of the car in the drawing, in pixels.
const side = { nose: 89, front: 197.6, rear: 519.7, tail: 619, ground: 604 };
const top = { left: 124, right: 351 };
const ends = { middle: 800, ground1: 318, ground2: 604 };
const px = (mm) => mm / 7.76;

const line = (x1, y1, x2, y2, w = 0.9) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke-width="${w}"/>`;
const tip = (x, y, dx, dy) => `<path d="M${x} ${y} l${dx * 8 + dy * 2.2} ${dy * 8 + dx * 2.2} l${-dy * 4.4} ${-dx * 4.4} z" stroke="none" fill="${INK}"/>`;
const label = (x, y, text, turn = 0) => `<text x="${x}" y="${y}" transform="rotate(${turn} ${x} ${y})">${text}</text>`;
/** A horizontal dimension, broken in the middle for its figure. */
const across = (a, b, y, text) => {
  const m = (a + b) / 2, gap = text ? 19 : 0;
  return line(a, y, m - gap, y) + line(m + gap, y, b, y) + tip(a, y, 1, 0) + tip(b, y, -1, 0) + (text ? label(m, y + 4, text) : "");
};
const drops = (xs, from, to) => xs.map((x) => line(x, from, x, to, 0.7)).join("");

const parts = [
  drops([side.nose, side.tail], side.ground - 24, 667), drops([side.front, side.rear], side.ground + 6, 641),
  across(side.nose, side.front, 635), across(side.front, side.rear, 635, "2497"), across(side.rear, side.tail, 635),
  across(side.nose, side.tail, 661, "4113"),
  // Width, beside the view from above.
  line(52, top.left, 150, top.left, 0.7), line(52, top.right, 150, top.right, 0.7),
  line(58, top.left, 58, 218), line(58, 257, 58, top.right), tip(58, top.left, 0, 1), tip(58, top.right, 0, -1), label(62, 237.5, "1781", -90),
  ...[[ends.ground1, 1486], [ends.ground2, 1516]].map(([ground, track]) => {
    const h = px(track) / 2;
    return drops([ends.middle - h, ends.middle + h], ground + 6, ground + 33) + across(ends.middle - h, ends.middle + h, ground + 27, String(track));
  }),
  `<text x="89" y="722" style="text-anchor:start;font-size:13px;letter-spacing:1.6px">M ROADSTER  E85  2006</text>`,
];
// The table: heading, one row per project (two lines when the name is long), empty rows to fill, title block.
const table = { left: 940, rule: 983, right: 1221, top: 71, foot: 684, row: 38.5, tall: 57 };
const text = (x, y, size, words, anchor = "start") => `<text x="${x}" y="${y}" style="text-anchor:${anchor};font-size:${size}px;letter-spacing:1px">${words}</text>`;
const rule = (y, from = table.left) => line(from, y, table.right, y, 1.6);
const wrap = (name) => {
  const lines = [""];
  for (const word of name.toUpperCase().split(" ")) {
    if (lines.at(-1) && lines.at(-1).length + word.length > 20) lines.push(word);
    else lines[lines.length - 1] = `${lines.at(-1)} ${word}`.trim();
  }
  return lines;
};
parts.push(text(1080, 58, 25, "PROJECTS", "middle"), rule(table.top));
let y = table.top;
projects.forEach(({ title }, i) => {
  const lines = wrap(title);
  parts.push(text(961, y + 26, 18.5, String(i + 1).padStart(2, "0"), "middle"), ...lines.map((l, k) => text(994, y + 26 + k * 21, 18.5, l)));
  y += lines.length > 1 ? table.tall : table.row;
  parts.push(rule(y));
});
if (y > table.foot) throw new Error("The project list no longer fits on the sheet");
const empty = Math.floor((table.foot - y) / table.row), height = (table.foot - y) / Math.max(1, empty);
for (let i = 1; i <= empty; i++) parts.push(rule(y + i * height));
parts.push(line(table.rule, table.top, table.rule, table.foot, 1.6), rule(733), rule(769), line(1123, 733, 1123, 769, 1.6),
  text(1077, 720, 32, "BAY 09", "middle"), text(953, 758, 19, "SHEET 1 OF 1"), text(953, 794, 19, "SCALE 1:10"));
const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${1248 * UP}" height="${832 * UP}" viewBox="0 0 1248 832">
  <style>text{font-family:"DIN Alternate","Avenir Next",sans-serif;font-size:12px;letter-spacing:.8px;text-anchor:middle;fill:${INK};stroke:none}</style>
  <g stroke="${INK}" opacity=".88">${parts.join("")}</g></svg>`;

const big = (file) => sharp(file).removeAlpha().resize(1248 * UP, 832 * UP, { kernel: "lanczos3" });
const cut = (image, left, top, width, height) => image.png().toBuffer().then((b) => sharp(b).extract({ left: left * UP, top: top * UP, width: width * UP, height: height * UP }).png().toBuffer());
const side_ = await cut(big(sheet), TABLE_X, 0, 1248 - TABLE_X, 832);
// Bare paper inside the frame: borrowed from the empty strip along the foot of the drawing, mirrored to size.
const strip = await cut(big(drawing), 330, 690, 278, 100);
const bare = await sharp({ create: { width: 278 * UP, height: 800 * UP, channels: 3, background: "#1c4b7c" } })
  .composite(await Promise.all([...Array(8)].map(async (_, i) => ({ input: i % 2 ? await sharp(strip).flip().toBuffer() : strip, left: 0, top: i * 100 * UP })))).png().toBuffer();
await big(drawing).composite([
  { input: side_, left: TABLE_X * UP, top: 0 },
  { input: await sharp(bare).extract({ left: 0, top: 0, width: 278 * UP, height: 774 * UP }).toBuffer(), left: 942 * UP, top: 29 * UP },
  { input: Buffer.from(svg) },
]).png().toFile(out);
console.log("saved", out);
