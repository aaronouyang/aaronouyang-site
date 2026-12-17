import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { parse } from "yaml";

const directory = join(process.cwd(), "articles");

export const posts = readdirSync(directory)
  .filter((file) => file.endsWith(".mdx"))
  .map((file) => {
    const source = readFileSync(join(directory, file), "utf8");
    const match = source.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n/);
    if (!match) throw new Error(`Missing front matter in ${file}`);
    const { title, date, description } = parse(match[1]) as {
      title: string; date: string; description: string;
    };
    const displayDate = new Date(date).toLocaleDateString("en-US", {
      dateStyle: "long", timeZone: "UTC",
    });
    return { slug: file.slice(0, -4), title, date, displayDate, description, body: source.slice(match[0].length) };
  })
  .sort((a, b) => b.date.localeCompare(a.date));
