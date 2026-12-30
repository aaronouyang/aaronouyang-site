"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { chooseMode, garageAllowed, rememberPlace, rememberedPlace, savedMode } from "../mode";
import type { Video } from "../videos/data";
import GaragePanel, { type GaragePost } from "./GaragePanel";
import "./garage.css";
import { pageFor } from "./places";
import { discardGarage, enterGarage, leaveGarage } from "./session";
import { SECTIONS, isSection, type GarageHandle, type SectionId } from "./types";

// The head script has already decided this visit opens in the garage, so do not wait for React to ask for its code.
if (typeof document !== "undefined" && document.documentElement.dataset.mode === "garage") import("./engine").catch(() => {}); // asked for again, and handled, in session.ts

type Mode = "pending" | "plain" | "garage";

const useIsoLayoutEffect = typeof window === "undefined" ? useEffect : useLayoutEffect;

type Start = { section: SectionId; detail: string | null };

/** What this entry of the tab's history says is open: how many steps deep, and how many of those it arrived with. */
function historyMark(): { steps: number; floor: number; section: string | null; detail: string | null } {
  return { steps: 0, floor: 0, section: null, detail: null, ...window.history.state?.garage };
}

function readPreference(): { mode: "plain" | "garage"; at: Start | null } {
  // Before anything else, so neither a shared garage link nor an old choice can bring it up.
  if (!garageAllowed()) return { mode: "plain", at: null };
  const params = new URLSearchParams(window.location.search);
  const at = params.get("at");
  const saved = savedMode();
  const last = rememberedPlace();
  const startAt = isSection(at) ? { section: at, detail: null } : isSection(last.section) ? { section: last.section, detail: last.detail } : null;
  if (params.has("plain")) return { mode: "plain", at: null };
  if (params.has("garage") || isSection(at)) return { mode: "garage", at: startAt };
  if (saved === "plain") return { mode: "plain", at: null };
  if (saved === "garage") return { mode: "garage", at: startAt };
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return { mode: calm ? "plain" : "garage", at: startAt };
}

type Props = { posts: GaragePost[]; videos: Video[] };

export default function GarageExperience({ posts, videos }: Props) {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("pending");
  // A garage that will not load says so, unless the visitor never asked for one: then they just get the plain page.
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [ready, setReady] = useState(false);
  const [progress, setProgress] = useState(0);
  const [entered, setEntered] = useState(false);
  const [focus, setFocus] = useState<SectionId | null>(null);
  // Something opened from within a section's card: a post's slug, or "oled".
  const [detail, setDetail] = useState<string | null>(null);

  const stageRef = useRef<HTMLDivElement>(null);
  const labelRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<GarageHandle | null>(null);
  const startAtRef = useRef<Start | null>(null);
  const lostAt = useRef(0);
  const [backTo, setBackTo] = useState("/");
  // On the way to a plain page that has not arrived yet.
  const [leaving, setLeaving] = useState(false);

  const content = useMemo(
    () => ({
      // Straight from the video host (it allows cross-origin use), with the site's image optimiser as a fallback.
      // The 480-wide size is plenty for a small tube, and is already letterboxed to 4:3.
      screens: videos.map((v) => {
        const url = `https://i.ytimg.com/vi/${v.id}/hqdefault.jpg`; // the WebP copies may not be read across sites
        return { url, fallback: `/_next/image?url=${encodeURIComponent(url)}&w=640&q=75` };
      }),
    }),
    [videos],
  );

  // Decide before first paint whether this visit gets the garage or the plain page.
  useIsoLayoutEffect(() => {
    const preference = readPreference();
    startAtRef.current = preference.at;
    if (preference.at) setBackTo(pageFor(preference.at));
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
    rememberPlace(id);
  }, []);
  const openDetail = useCallback((next: string | null) => {
    setDetail(next);
    // Always follows a select(), so the section on record is the one this belongs to.
    rememberPlace(rememberedPlace().section, next);
  }, []);
  const live = useRef({ select, openDetail, detail });
  useEffect(() => {
    live.current = { select, openDetail, detail };
  });

  useIsoLayoutEffect(() => {
    if (mode !== "garage") return;
    const stage = stageRef.current;
    if (!stage) return;
    const root = document.documentElement;
    root.dataset.mode = "garage";

    let gone = false;
    const startAt = startAtRef.current;
    const fail = (error: unknown) => {
      if (gone) return;
      console.warn("[garage] could not load", error);
      setReady(false);
      if (savedMode() === "garage") setFailed(true);
      else setMode("plain");
    };

    enterGarage({
      stage,
      content,
      startAt: startAt?.section ?? null,
      callbacks: {
        onProgress: (fraction) => !gone && setProgress(fraction),
        onReady: () => {
          if (gone) return;
          setReady(true);
          setBackTo("/");
        },
        onSelect: (id) => !gone && live.current.select(id),
        onLost: () => {
          if (gone) return;
          discardGarage();
          // Rebuild once without troubling anyone. If it is lost again soon after, stop and say so.
          const now = Date.now();
          const again = now - lostAt.current < 60_000;
          lostAt.current = now;
          if (again) fail(new Error("graphics context lost twice"));
          else setAttempt((n) => n + 1);
        },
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
    }).then((handle) => {
      if (gone) return;
      handleRef.current = handle;
      // Opening on a section goes through the same path as clicking it.
      if (!startAt) return;
      live.current.select(startAt.section);
      if (startAt.detail) live.current.openDetail(startAt.detail);
    }, fail);

    return () => {
      gone = true;
      leaveGarage();
      handleRef.current = null;
      delete root.dataset.mode;
      setLeaving(false);
      setFailed(false);
      setReady(false);
      setProgress(0);
      setEntered(false);
      setFocus(null);
      setDetail(null);
    };
  }, [mode, content, attempt]);

  useIsoLayoutEffect(() => {
    if (mode === "plain") delete document.documentElement.dataset.mode;
  }, [mode]);

  useEffect(() => {
    if (mode !== "garage") return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      // One step at a time: out of the post, then out of the card.
      if (live.current.detail) live.current.openDetail(null);
      else live.current.select(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mode]);

  // The browser's Back button closes what is open, one step at a time, instead of leaving the site. Each step
  // opened (a card, then something on it) is an entry in the tab's history that says what it shows. What the
  // garage opened on is not a step: Back from there returns to the page the visitor came from.
  const steps = focus ? (detail ? 2 : 1) : 0;
  const landed = useRef(false);
  const unwinding = useRef(false);
  const settle = useRef(() => {});
  useEffect(() => {
    settle.current = () => {
      const { steps: recorded, floor } = historyMark();
      const mark = (n: number, from: number) => ({ ...window.history.state, garage: { steps: n, floor: from, section: focus, detail: n === 2 ? detail : null } });
      if (!landed.current && !recorded) {
        window.history.replaceState(mark(steps, steps), "");
      } else if (steps < recorded && recorded > floor) {
        // Closed by other means: take back the entries it added. Carries on in the popstate, below.
        unwinding.current = true;
        window.history.go(Math.max(steps, floor) - recorded);
        return;
      } else {
        const now = Math.min(steps, recorded);
        window.history.replaceState(mark(now, Math.min(floor, now)), "");
        for (let n = now + 1; n <= steps; n++) window.history.pushState(mark(n, Math.min(floor, now)), "");
      }
      landed.current = true;
    };
    // Not before the garage has opened on the spot it was asked for, or a reload would look like a closed card.
    if (mode === "garage" && ready && handleRef.current && !unwinding.current) settle.current();
  }, [mode, ready, steps, focus, detail]);
  useEffect(() => {
    if (mode !== "garage") return;
    const onPop = () => {
      if (window.location.pathname !== "/") return;
      if (unwinding.current) {
        unwinding.current = false;
        settle.current(); // something may have been opened meanwhile
        return;
      }
      const at = historyMark();
      if (!at.steps || !isSection(at.section)) return live.current.select(null);
      live.current.select(at.section);
      if (at.detail) live.current.openDetail(at.detail);
    };
    window.addEventListener("popstate", onPop);
    return () => {
      window.removeEventListener("popstate", onPop);
      landed.current = unwinding.current = false;
    };
  }, [mode]);

  // Closing a card takes the focused button with it. Hand focus back to the section's label.
  const navRef = useRef<HTMLElement>(null);
  const lastFocus = useRef<SectionId | null>(null);
  useEffect(() => {
    const closed = lastFocus.current;
    lastFocus.current = focus;
    if (focus || !closed || document.activeElement !== document.body) return;
    navRef.current?.querySelector<HTMLElement>(`[data-section="${closed}"]`)?.focus({ preventScroll: true });
  }, [focus]);

  // The plain page showing the same thing. While still loading, that is the page the visitor came from.
  const page = focus ? pageFor({ section: focus, detail }) : backTo;
  useEffect(() => {
    if (mode === "garage" && page !== "/") router.prefetch(page);
  }, [mode, page, router]);

  if (mode !== "garage") return null;

  const leave = () => {
    chooseMode("plain");
    rememberPlace(null);
    startAtRef.current = null;
    const { steps: recorded, floor } = historyMark();
    const added = recorded - floor;
    // Another page: the garage stays up until that page is ready, so the home page never flashes past.
    if (page !== "/") {
      setLeaving(true);
      return added ? router.replace(page) : router.push(page);
    }
    const toFooter = focus === "contact";
    const arrive = () => { if (toFooter) requestAnimationFrame(() => document.querySelector(".site-footer")?.scrollIntoView({ block: "end" })); };
    setMode("plain");
    if (!added) return arrive();
    window.addEventListener("popstate", arrive, { once: true });
    window.history.go(-added);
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

      <nav ref={navRef} className="garage-nav" aria-label="Sections">
          {SECTIONS.map((section) => (
            <button
              key={section.id}
              data-section={section.id}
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

      <button type="button" className="garage-plain" data-leaving={leaving} aria-busy={leaving} onClick={leave}>
        plain site
      </button>

      <div ref={labelRef} className="garage-label" data-visible="false" aria-hidden="true">
        <div className="garage-tape">
          <strong />
          <span />
        </div>
      </div>

      {failed && (
        <div className="garage-loading garage-failed" role="alert">
          <p>The garage didn&apos;t load</p>
          <span>Check your connection and try again. The plain site has everything too.</span>
          <button type="button" onClick={() => setAttempt((n) => n + 1)}>try again</button>
        </div>
      )}

      {!ready && !failed && (
        <div className="garage-loading" role="status">
          <p>Opening the garage</p>
          <div className="garage-progress"><span style={{ transform: `scaleX(${progress})` }} /></div>
        </div>
      )}

      {ready && !entered && (
        <p className="garage-hint" role="status">Everything on this site is somewhere in this garage. Click what you want to see.</p>
      )}

      {focus && (
        <GaragePanel
          key={focus}
          id={focus}
          detail={detail}
          posts={posts}
          videos={videos}
          onDetail={openDetail}
          onSection={select}
          onClose={() => select(null)}
        />
      )}
    </div>
  );
}
