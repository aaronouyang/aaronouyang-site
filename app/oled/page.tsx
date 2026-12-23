import { IBM_Plex_Mono } from "next/font/google";
import SiteShell from "../components/SiteShell";
import { oledIntro } from "../content";
import OledChecker from "./OledChecker";
import OledExplainer from "./OledExplainer";

const plexMono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin"],
  weight: "400",
});

export const metadata = {
  title: "OLED Wallpaper Checker",
  description: "Find out how much of your wallpaper is true black. Check an uploaded or pasted image privately, right on your device.",
  alternates: { canonical: "/oled" },
};

export default function OledPage() {
  return (
    <SiteShell title="OLED Wallpaper Checker" className={`tool-page ${plexMono.variable}`}>
      <p className="page-intro">{oledIntro}</p>
      <OledChecker />
      <OledExplainer />
    </SiteShell>
  );
}
