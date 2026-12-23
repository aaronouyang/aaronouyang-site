export type SiteMode = "plain" | "garage";

const KEY = "site-mode";
const AT_KEY = "garage-at";

/**
 * Phones and tablets only ever get the plain site: the garage is too heavy for them. The inline script in
 * app/layout.tsx decides, before anything is drawn, by whether touch is the main way of pointing (so a
 * narrow window on a laptop, or a laptop with a touch screen, still gets the garage).
 */
export function garageAllowed() {
  return document.documentElement.dataset.device !== "touch";
}

/**
 * Which version of the site this visitor is in. The garage and the plain site never link into each
 * other: the only crossings are "plain site" in the garage and the garage button in the plain header.
 *
 * The choice is kept for next time (localStorage), but the current tab has the last word
 * (sessionStorage), so someone who arrives on a plain page stays plain when they click through to "/".
 * The inline script in app/layout.tsx reads the same two keys in the same order.
 */
export function savedMode(): SiteMode | null {
  try {
    const value = sessionStorage.getItem(KEY) ?? localStorage.getItem(KEY);
    return value === "plain" || value === "garage" ? value : null;
  } catch {
    return null; // Storage can be blocked.
  }
}

/** The visitor used one of the two switches. */
export function chooseMode(mode: SiteMode) {
  try {
    localStorage.setItem(KEY, mode);
    sessionStorage.setItem(KEY, mode);
  } catch {
    // The choice just won't persist.
  }
}

/** This tab is on a plain page, however it got here. Does not change the choice kept for next time. */
export function stayPlain() {
  try {
    sessionStorage.setItem(KEY, "plain");
  } catch {
    // Same as above.
  }
}

/** Where the garage opens, so that reloading, or coming from the matching plain page, lands in the same spot. */
export function rememberPlace(section: string | null, detail?: string | null) {
  try {
    if (section) sessionStorage.setItem(AT_KEY, detail ? `${section}/${detail}` : section);
    else sessionStorage.removeItem(AT_KEY);
  } catch {
    // It opens on the wide view instead.
  }
}

export function rememberedPlace(): { section: string | null; detail: string | null } {
  try {
    const [section, detail] = (sessionStorage.getItem(AT_KEY) ?? "").split("/");
    return { section: section || null, detail: detail || null };
  } catch {
    return { section: null, detail: null };
  }
}
