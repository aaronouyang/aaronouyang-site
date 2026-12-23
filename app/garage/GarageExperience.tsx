"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { chooseMode, savedMode } from "../mode";
import type { Video } from "../videos/data";
import GaragePanel, { type GaragePost } from "./GaragePanel";
import "./garage.css";
import { SECTIONS, isSection, type GarageHandle, type SectionId } from "./types";

type Mode = "pending" | "plain" | "garage";

const AT_KEY = "garage-at";
const useIsoLayoutEffect = typeof window === "undefined" ? useEffect : useLayoutEffect;

function readPreference(): { mode: "plain" | "garage"; at: SectionId | null } {
  const params = new URLSearchParams(window.location.search);
  const at = params.get("at");
  const saved = savedMode();
  let last: string | null = null;
  try {
    last = sessionStorage.getItem(AT_KEY);
  } catch {
    // Storage can be blocked; fall through to defaults.
  }
  const startAt = isSection(at) ? at : isSection(last) ? last : null;
  if (params.has("plain")) return { mode: "plain", at: null };
  if (params.has("garage") || isSection(at)) return { mode: "garage", at: startAt };
  if (saved === "plain") return { mode: "plain", at: null };
  if (saved === "garage") return { mode: "garage", at: startAt };
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return { mode: calm ? "plain" : "garage", at: startAt };
}

type Props = { posts: GaragePost[]; videos: Video[] };

export default function GarageExperience({ posts, videos }: Props) {
  const [mode, setMode] = useState<Mode>("pending");
  const [ready, setReady] = useState(false);
  const [progress, setProgress] = useState(0);
  const [entered, setEntered] = useState(false);
  const [focus, setFocus] = useState<SectionId | null>(null);
  // Something opened from within a section's card: a post's slug, or "oled".
  const [detail, setDetail] = useState<string | null>(null);

  const stageRef = useRef<HTMLDivElement>(null);
  const labelRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<GarageHandle | null>(null);
  const startAtRef = useRef<SectionId | null>(null);

  const content = useMemo(
    () => ({
      // Straight from the video host (it allows cross-origin use), with the site's image optimiser as a fallback.
      screens: videos.map((v) => ({
        url: v.thumbnail,
        fallback: `/_next/image?url=${encodeURIComponent(v.thumbnail)}&w=640&q=75`,
      })),
    }),
    [videos],
  );

  // Decide before first paint whether this visit gets the garage or the plain page.
  useIsoLayoutEffect(() => {
    const preference = readPreference();
    startAtRef.current = preference.at;
    const params = new URLSearchParams(window.location.search);
    if (params.has("garage") || params.has("plain") || params.has("at")) {
      chooseMode(preference.mode);
      // Tidy the address bar once the router has settled, keeping its history state intact.
      setTimeout(() => window.history.replaceState(window.history.state, "", window.location.pathname), 0);
    }
    setMode(preference.mode);
    const enter = () => {
      chooseMode("garage");
      setMode("garage");
    };
    window.addEventListener("site:garage", enter);
    return () => window.removeEventListener("site:garage", enter);
  }, []);

  const select = useCallback((id: SectionId | null) => {
    setFocus(id);
    setDetail(null);
    if (id) setEntered(true);
    handleRef.current?.focus(id);
    try {
      if (id) sessionStorage.setItem(AT_KEY, id);
      else sessionStorage.removeItem(AT_KEY);
    } catch {
      // Only costs the return-to-object nicety.
    }
  }, []);
  const live = useRef({ select, detail });
  useEffect(() => {
    live.current = { select, detail };
  });

  useIsoLayoutEffect(() => {
    if (mode !== "garage") return;
    const stage = stageRef.current;
    if (!stage) return;
    const root = document.documentElement;
    root.dataset.mode = "garage";
    const canvas = document.createElement("canvas");
    canvas.className = "garage-canvas";
    canvas.setAttribute("aria-hidden", "true");
    stage.appendChild(canvas);

    let cancelled = false;
    let handle: GarageHandle | null = null;
    const startAt = startAtRef.current;

    (async () => {
      try {
        const { createGarage } = await import("./engine");
        const created = await createGarage(canvas, {
          content,
          startAt,
          callbacks: {
            onProgress: (fraction) => !cancelled && setProgress(fraction),
            onReady: () => !cancelled && setReady(true),
            onSelect: (id) => !cancelled && live.current.select(id),
            onHover: (id, x, y) => {
              const el = labelRef.current;
              if (!el) return;
              if (!id) {
                el.dataset.visible = "false";
                return;
              }
              const section = SECTIONS.find((s) => s.id === id);
              el.dataset.visible = "true";
              el.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
              if (el.dataset.id !== id) {
                el.dataset.id = id;
                el.querySelector("strong")!.textContent = section?.label ?? "";
                el.querySelector("span")!.textContent = section?.object ?? "";
              }
            },
          },
        });
        if (cancelled) return created.dispose();
        handle = created;
        handleRef.current = created;
        // Opening on a section goes through the same path as clicking it, so it is remembered for Back.
        if (startAt) live.current.select(startAt);
      } catch (error) {
        // No WebGL, or the scene failed to load: the plain site is still right there.
        if (!cancelled) {
          console.warn("[garage] falling back to the plain site", error);
          setMode("plain");
        }
      }
    })();

    return () => {
      cancelled = true;
      handle?.dispose();
      handleRef.current = null;
      canvas.remove();
      delete root.dataset.mode;
      setReady(false);
      setProgress(0);
      setEntered(false);
      setFocus(null);
      setDetail(null);
    };
  }, [mode, content]);

  useIsoLayoutEffect(() => {
    if (mode === "plain") delete document.documentElement.dataset.mode;
  }, [mode]);

  useEffect(() => {
    if (mode !== "garage") return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      // One step at a time: out of the post, then out of the card.
      if (live.current.detail) setDetail(null);
      else live.current.select(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mode]);

  if (mode !== "garage") return null;

  const leave = () => {
    chooseMode("plain");
    startAtRef.current = null;
    try {
      sessionStorage.removeItem(AT_KEY);
    } catch {
      // Nothing to clear.
    }
    setMode("plain");
  };

  return (
    <div className="garage-root" data-ready={ready} data-entered={entered} data-focus={focus ?? "none"}>
      <button type="button" className="garage-skip" onClick={leave}>
        Skip the 3D garage and read the plain site
      </button>
      <div ref={stageRef} className="garage-stage" />

      <header className="garage-top">
        <p className="garage-brand">Aaron Ouyang</p>
      </header>

      <nav className="garage-nav" aria-label="Sections">
          {SECTIONS.map((section) => (
            <button
              key={section.id}
              type="button"
              disabled={!ready}
              aria-current={focus === section.id ? "true" : undefined}
              onClick={(event) => {
                if (event.detail > 0) event.currentTarget.blur();
                select(focus === section.id ? null : section.id);
              }}
            >
              {section.label}
            </button>
          ))}
      </nav>

      <button type="button" className="garage-plain" onClick={leave}>
        plain site
      </button>

      <div ref={labelRef} className="garage-label" data-visible="false" aria-hidden="true">
        <div className="garage-tape">
          <strong />
          <span />
        </div>
      </div>

      {!ready && (
        <div className="garage-loading" role="status">
          <p>Opening the garage</p>
          <div className="garage-progress"><span style={{ transform: `scaleX(${progress})` }} /></div>
        </div>
      )}

      {ready && !entered && (
        <p className="garage-hint">Everything on this site is somewhere in this garage. Click what you want to see.</p>
      )}

      {focus && (
        <GaragePanel
          key={focus}
          id={focus}
          detail={detail}
          posts={posts}
          videos={videos}
          onDetail={setDetail}
          onSection={select}
          onClose={() => select(null)}
        />
      )}
    </div>
  );
}
