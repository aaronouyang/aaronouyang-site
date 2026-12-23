"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { chooseMode, garageAllowed, rememberSection, stayPlain } from "../mode";

const stops: [string, string][] = [
  ["/projects", "projects"],
  ["/oled", "projects"],
  ["/writing", "writing"],
  ["/videos", "videos"],
  ["/3d", "three"],
];

/** Header button that swaps the plain site for the 3D garage. Hidden on phones and tablets, in globals.css. */
export default function GarageLink() {
  const pathname = usePathname();
  const router = useRouter();
  const stop = stops.find(([path]) => pathname.startsWith(path))?.[1] ?? "about";

  // Every page but "/" exists only as a plain page, so being on one means this tab is in the plain site.
  useEffect(() => {
    if (pathname === "/" || !garageAllowed()) return;
    stayPlain();
    router.prefetch("/");
  }, [pathname, router]);

  return (
    <a
      className="drive-link"
      href={`/?garage&at=${stop}`}
      onClick={(event) => {
        // Opening in a new tab uses the address above, which carries everything the new tab needs.
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (pathname === "/") {
          window.dispatchEvent(new Event("site:garage"));
          return;
        }
        // Move without reloading, so a garage this tab already has is still there.
        chooseMode("garage");
        rememberSection(stop);
        router.push("/");
      }}
    >
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
        <path d="M3 10.5 12 4l9 6.5V20H3z" />
        <path d="M7 20v-7h10v7M7 15.3h10M7 17.7h10" />
      </svg>
      <span className="sr-only">Explore the site as a 3D garage</span>
    </a>
  );
}
