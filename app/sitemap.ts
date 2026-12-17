import { posts } from "./writing/posts";
import type { MetadataRoute } from "next";
import { siteUrl } from "./site";

const routes = [
  { path: "", priority: 1 },
  { path: "/projects", priority: 0.8 },
  { path: "/writing", priority: 0.8 },
  ...posts.map(({ slug }) => ({ path: `/writing/${slug}`, priority: 0.7 })),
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
