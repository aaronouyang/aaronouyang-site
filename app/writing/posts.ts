import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { parse } from "yaml";

const directory = join(process.cwd(), "articles");

/** The first sentences of a post, as plain text, for search results and link previews. */
function opening(body: string) {
  const text = body.trim().split(/\n\s*\n/)[0].replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/[*_`]|&#x20;/g, "").replace(/\s+/g, " ");
  return text.length <= 160 ? text : `${text.slice(0, 157).replace(/[,;:]?\s+\S*$/, "")}...`;
}

export const posts = readdirSync(directory)
  .filter((file) => file.endsWith(".mdx"))
  .map((file) => {
    const source = readFileSync(join(directory, file), "utf8");
    const match = source.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n/);
    if (!match) throw new Error(`Missing front matter in ${file}`);
    const { title, date, description } = parse(match[1]) as {
      title: string; date: string; description?: string;
    };
    const body = source.slice(match[0].length);
    const displayDate = new Date(date).toLocaleDateString("en-US", {
      dateStyle: "long", timeZone: "UTC",
    });
    return { slug: file.slice(0, -4), title, date, displayDate, description: description ?? opening(body), body };
  })
  .sort((a, b) => b.date.localeCompare(a.date));
