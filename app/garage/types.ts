export type SectionId = "about" | "projects" | "writing" | "videos" | "three" | "contact";

/** Site sections and the object in the garage that stands for each. */
export const SECTIONS: { id: SectionId; label: string; title: string; object: string; href?: string }[] = [
  { id: "about", label: "about", title: "About", object: "the car under the cover", href: "/" },
  { id: "projects", label: "projects", title: "Projects", object: "the blueprint on the bench", href: "/projects" },
  { id: "writing", label: "writing", title: "Writing", object: "the stack of books", href: "/writing" },
  { id: "videos", label: "videos", title: "Videos", object: "the old televisions", href: "/videos" },
  { id: "three", label: "3D", title: "3D Work", object: "the printer on the cart", href: "/3d" },
  { id: "contact", label: "contact", title: "Contact", object: "the notice board" },
];

export const isSection = (value: string | null): value is SectionId => SECTIONS.some((s) => s.id === value);

export type GarageContent = {
  /** Image URLs shown on the television screens, with a fallback source for each. */
  screens: { url: string; fallback: string }[];
};

export type GarageCallbacks = {
  onProgress?: (fraction: number) => void;
  onReady?: () => void;
  /** Pointer is over a clickable object (or left it). x and y are CSS pixels for a label. */
  onHover?: (id: SectionId | null, x: number, y: number) => void;
  /** A clickable object was clicked or tapped. */
  onSelect?: (id: SectionId) => void;
};

export type GarageHandle = {
  /** Move the camera to a section's object, or back to the wide view with null. */
  focus(id: SectionId | null): void;
  dispose(): void;
};
