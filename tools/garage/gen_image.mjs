// Generates an image through OpenRouter and saves it as a PNG.
//   node tools/garage/gen_image.mjs <out.png> "<prompt>" [input-image ...]
// Reads OPENROUTER_API_KEY from the environment or .env.local. Never logs it.
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { extname } from "node:path";

const [out, prompt, ...inputs] = process.argv.slice(2);
if (!out || !prompt) {
  console.error('usage: gen_image.mjs <out.png> "<prompt>" [input-image ...]');
  process.exit(1);
}
let key = process.env.OPENROUTER_API_KEY;
if (!key && existsSync(".env.local")) {
  key = readFileSync(".env.local", "utf8").match(/^OPENROUTER_API_KEY=(.*)$/m)?.[1]?.trim().replace(/^["']|["']$/g, "");
}
if (!key) throw new Error("OPENROUTER_API_KEY is not set");

const content = [{ type: "text", text: prompt }];
for (const file of inputs) {
  const mime = extname(file).toLowerCase() === ".png" ? "image/png" : "image/jpeg";
  content.push({ type: "image_url", image_url: { url: `data:${mime};base64,${readFileSync(file).toString("base64")}` } });
}
const body = {
  model: process.env.IMAGE_MODEL || "google/gemini-nano-banana-3",
  modalities: ["image", "text"],
  messages: [{ role: "user", content }],
};
if (process.env.ASPECT) body.image_config = { aspect_ratio: process.env.ASPECT };

const res = await fetch("https://openrouter.ai/api/v1/chat/completions", {
  method: "POST",
  headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
const json = await res.json();
const image = json.choices?.[0]?.message?.images?.[0]?.image_url?.url;
if (!image) {
  console.error("no image returned:", JSON.stringify(json).slice(0, 600));
  process.exit(1);
}
writeFileSync(out, Buffer.from(image.split(",")[1], "base64"));
console.log("saved", out, "cost", json.usage?.cost ?? "?");
