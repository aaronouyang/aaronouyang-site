// Shared copy for the plain pages and the cards in the garage. Keep wording verbatim.

export type BioItem = { before: string; link: string; href: string; after?: string };

export const bio: { heading: string; items: BioItem[] }[] = [
  {
    heading: "currently",
    items: [
      { before: "engineer @ ", link: "RAVL", href: "https://www.ravl.io/" },
      { before: "founder @ ", link: "Noctia", href: "https://www.noctia.ca/" },
      {
        before: "building ",
        link: "MergeGlass",
        href: "https://mergeglass.dev/",
        after: ", the Git client I always dreamed of",
      },
    ],
  },
  {
    heading: "previously",
    items: [
      { before: "CS @ ", link: "Queen's", href: "https://www.queensu.ca/" },
      { before: "built ", link: "DPAD", href: "https://dpad.quest/" },
      { before: "software engineer @ ", link: "Mi Education", href: "https://miedu.ca/" },
      { before: "3D designer @ ", link: "IYK", href: "https://iyk.app" },
    ],
  },
];

export const projects = [
  {
    title: "Whereish",
    description: "A daily geography guessing game with a heatmap of other players' guesses.",
    href: "https://whereish.xyz/",
  },
  {
    title: "MergeGlass",
    description:
      "A Git client for Mac that shows your branches and commits on an interactive graph. Preview a merge or rebase on a copy of your repo before applying it.",
    href: "https://mergeglass.dev/",
  },
  {
    title: "Noctia",
    description:
      "After-hours AI receptionist that captures, summarizes, and prioritizes patient calls when offices are closed, helping staff review and follow up more efficiently. Increased after-hours call triage time efficiency by 300%.",
    href: "https://www.noctia.ca/",
  },
  {
    title: "DPAD",
    description: "Beli for video games.",
    href: "https://dpad.quest/",
  },
  {
    title: "YouTube Subscription Folders",
    description: "Got sick of the inability to organize Youtube subscriptions.",
    href: "https://chromewebstore.google.com/detail/youtube-subscription-fold/lfhpffnakgkibgfggclnnijmphgclcmk",
  },
  {
    title: "OLED Wallpaper Checker",
    description:
      "I use wallpapers that are mostly true black to save battery on my phone and I wanted to see exactly how black my wallpaper was.",
    href: "/oled",
  },
  {
    title: "3D Work",
    description:
      "Selected 3D work spanning commercial and personal projects. Full archive coming soon.",
    href: "/3d",
  },
];

export const footerLinks = [
  { href: "https://github.com/aaronouyang", label: "GitHub" },
  { href: "https://www.linkedin.com/in/aaronletianouyang", label: "LinkedIn" },
  { href: "https://www.youtube.com/@aaron_ouyang", label: "YouTube" },
  { href: "https://x.com/aaronouyang_", label: "X" },
  { href: "/AaronOuyang_Resume.pdf", label: "Resume" },
  { href: "mailto:aaron.ouyang05@gmail.com", label: "Email" },
];

export const threeD = {
  intro:
    "I spent several years delivering professional 3D design work. A curated selection will live here soon.",
  note:
    "I'll add featured pieces, case studies, and process notes. For now, view my professional 3D portfolio. Personal art lives on ArtStation.",
  links: [
    {
      label: "view the portfolio",
      href: "https://www.figma.com/deck/ILevoHEMtB8pjgQzPGyReq/Portfolio?node-id=1-2595&t=XAZFTDxvnXUT1hOO-1",
    },
    { label: "visit ArtStation", href: "https://aaronouyang.artstation.com/" },
  ],
};

export const videoLinks: string[] = [
  // Add public YouTube links here. Titles and thumbnails are derived automatically.
  "https://youtu.be/Cz-Vunz7ZI0",
  "https://youtu.be/aeINEo7QErA",
  "https://youtu.be/yHYkUJGckoU",
  "https://youtu.be/JInT2dtn44Y",
  "https://youtu.be/hmxdJPh4U80",
];

export const oledIntro = "See what percentage of your wallpaper is true black.";
