import type { MetadataRoute } from "next";
import { siteUrl } from "./site";

const routes = [
  { path: "", priority: 1 },
  { path: "/projects", priority: 0.8 },
  { path: "/oled", priority: 0.7 },
  { path: "/videos", priority: 0.6 },
  { path: "/3d", priority: 0.5 },
];

export default function sitemap(): MetadataRoute.Sitemap {
  return routes.map(({ path, priority }) => ({
    url: `${siteUrl}${path}`,
    changeFrequency: "monthly",
    priority,
  }));
}
