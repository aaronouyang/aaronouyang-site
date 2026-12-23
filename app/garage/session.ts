import type { GarageCallbacks, GarageContent, GarageHandle, SectionId } from "./types";

/**
 * The one garage this tab has. Switching to the plain site only pauses it, so switching back shows it at
 * once, with nothing to download and no new graphics context to ask for. It outlives the component that
 * shows it, including while the visitor walks around the plain pages.
 */
type Session = { canvas: HTMLCanvasElement; ready: Promise<GarageHandle>; handle: GarageHandle | null; callbacks: GarageCallbacks; progress: number; startAt: SectionId | null };

let session: Session | null = null;
let idle: ReturnType<typeof setTimeout> | undefined;

const KEEP_FOR = 10 * 60_000; // then give the memory back
const STALLED = 25_000; // no progress for this long counts as failed

export type Enter = { stage: HTMLElement; content: GarageContent; startAt: SectionId | null; callbacks: GarageCallbacks };

/** Show the garage in `stage`, building it only if this tab does not have one yet. Rejects if it cannot be built. */
export function enterGarage({ stage, content, startAt, callbacks }: Enter): Promise<GarageHandle> {
  clearTimeout(idle);
  if (!session) session = build(content, startAt);
  const current = session;
  current.callbacks = callbacks;
  current.startAt = startAt;
  stage.appendChild(current.canvas);
  if (current.handle) current.handle.resume(startAt);
  else callbacks.onProgress?.(current.progress);
  return current.ready;
}

/** Put the garage away, paused. Loading carries on in the background if it had not finished. */
export function leaveGarage() {
  if (!session) return;
  session.callbacks = {};
  session.handle?.pause();
  session.canvas.remove();
  clearTimeout(idle);
  idle = setTimeout(discardGarage, KEEP_FOR);
}

/** Throw the garage away, so the next visit builds a new one. */
export function discardGarage() {
  clearTimeout(idle);
  const old = session;
  session = null;
  if (!old) return;
  old.callbacks = {};
  old.canvas.remove();
  old.ready.then((handle) => handle.dispose(), () => {});
}

function build(content: GarageContent, startAt: SectionId | null): Session {
  const canvas = document.createElement("canvas");
  canvas.className = "garage-canvas";
  canvas.setAttribute("aria-hidden", "true");
  const made: Session = { canvas, handle: null, callbacks: {}, progress: 0, startAt, ready: Promise.resolve(null as never) };

  let stalled = () => {};
  let watchdog: ReturnType<typeof setTimeout>;
  const alive = () => {
    clearTimeout(watchdog);
    watchdog = setTimeout(() => stalled(), STALLED);
  };
  const timeout = new Promise<never>((_, reject) => {
    stalled = () => reject(new Error("The garage stopped loading"));
  });
  alive();

  const engine = import("./engine").then(({ createGarage }) =>
    createGarage(canvas, {
      content,
      startAt,
      // Looked up on every call: whoever is showing the garage changes as the visitor comes and goes.
      callbacks: {
        onProgress: (fraction) => {
          made.progress = fraction;
          alive();
          made.callbacks.onProgress?.(fraction);
        },
        onReady: () => made.callbacks.onReady?.(),
        onHover: (id, x, y) => made.callbacks.onHover?.(id, x, y),
        onSelect: (id) => made.callbacks.onSelect?.(id),
        onLost: () => made.callbacks.onLost ? made.callbacks.onLost() : session === made && discardGarage(),
      },
    }),
  );
  made.ready = Promise.race([engine, timeout]).then(
    (handle) => {
      clearTimeout(watchdog);
      made.handle = handle;
      // Finished after the visitor had already left again.
      if (!canvas.isConnected) handle.pause();
      // Left and came back to a different section while it was still loading.
      else if (made.startAt !== startAt) handle.resume(made.startAt);
      return handle;
    },
    (error) => {
      clearTimeout(watchdog);
      canvas.remove();
      if (session === made) session = null;
      engine.then((late) => late.dispose(), () => {});
      throw error;
    },
  );
  // Nobody may be listening by the time this fails.
  made.ready.catch(() => {});
  return made;
}
