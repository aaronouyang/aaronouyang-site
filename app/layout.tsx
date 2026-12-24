import type { Metadata } from "next";
import { Barlow, Big_Shoulders_Stencil, Caveat } from "next/font/google";
import bake from "./garage/manifest.json";
import "./globals.css";
import { siteDescription, siteName, siteUrl } from "./site";

// Road-sign sans for reading, a paint stencil for headings, marker handwriting for labels.
const body = Barlow({
  variable: "--font-body",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  style: ["normal", "italic"],
});

const display = Big_Shoulders_Stencil({
  variable: "--font-display",
  subsets: ["latin"],
  weight: ["700", "800"],
  display: "swap",
  // No fallback metrics are published for this face.
  adjustFontFallback: false,
});

const hand = Caveat({
  variable: "--font-hand",
  subsets: ["latin"],
  weight: ["500", "600"],
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: siteName,
    template: `%s | ${siteName}`,
  },
  description: siteDescription,
  authors: [{ name: siteName, url: siteUrl }],
  openGraph: {
    type: "website",
    siteName,
    locale: "en_US",
  },
  twitter: {
    card: "summary_large_image",
  },
  icons: {
    icon: "/icon.png",
  },
};

// Fetched while the page's own code is still on its way, when the visit is going to open in the garage.
const GARAGE_FIRST = ["models.bin", "probe.webp", ...["shell", "floor", "car"].flatMap((g) => [`tex/draft/${g}_color.webp`, `tex/draft/${g}_light.webp`])]
  .map((file) => `/garage/${file}?v=${bake.version}`);

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: `try{if(localStorage.getItem('site-theme')==='light')document.documentElement.dataset.theme='light'}catch{}try{if(matchMedia('(hover: none) and (pointer: coarse)').matches||/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent))document.documentElement.dataset.device='touch';else if(location.pathname==='/'){var q=location.search,m=sessionStorage.getItem('site-mode')||localStorage.getItem('site-mode'),d=/[?&](garage|at)\\b/.test(q)?1:/[?&]plain\\b/.test(q)?0:m==='garage'?1:m==='plain'?0:!matchMedia('(prefers-reduced-motion: reduce)').matches;if(d){document.documentElement.dataset.mode='garage';${JSON.stringify(GARAGE_FIRST)}.forEach(function(h){var l=document.createElement('link');l.rel='preload';l.as='fetch';l.crossOrigin='anonymous';l.fetchPriority='low';l.href=h;document.head.appendChild(l)})}}}catch{}` }} />
      </head>
      <body
        className={`${body.variable} ${display.variable} ${hand.variable} antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
