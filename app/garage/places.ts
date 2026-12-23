import { siteUrl } from "../site";
import type { SectionId } from "./types";

/** A spot in the garage: a section, and what is open on its card (a post's slug, or "oled"), if anything. */
export type Place = { section: SectionId; detail?: string | null };

/** Each plain page and the spot in the garage that holds the same content. Switching versions uses this both ways. */
const PLACES: Record<string, Place> = {
  "/": { section: "about" },
  "/projects": { section: "projects" },
  "/oled": { section: "projects", detail: "oled" },
  "/writing": { section: "writing" },
  "/videos": { section: "videos" },
  "/3d": { section: "three" },
};
const POST = "/writing/";

const host = (url: URL) => url.hostname.replace(/^www\./, "");

/** The spot for a page of this site, or null for a link that leaves it. */
export function placeFor(href: string): Place | null {
  const url = new URL(href, siteUrl);
  if (host(url) !== host(new URL(siteUrl))) return null;
  const path = url.pathname.replace(/(.)\/$/, "$1");
  if (path.startsWith(POST)) return { section: "writing", detail: path.slice(POST.length) };
  return PLACES[path] ?? null;
}

/** The plain page for a spot. Contact has no page of its own: its links are in every page's footer. */
export function pageFor({ section, detail }: Place): string {
  if (section === "writing" && detail) return POST + detail;
  const match = Object.entries(PLACES).find(([, p]) => p.section === section && (p.detail ?? null) === (detail ?? null));
  return match?.[0] ?? "/";
}
