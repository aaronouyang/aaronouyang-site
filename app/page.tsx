import Link from "next/link";
import SiteShell from "./components/SiteShell";

import { siteUrl } from "./site";

export const metadata = {
  alternates: { canonical: "/" },
};

const personJsonLd = {
  "@context": "https://schema.org",
  "@type": "Person",
  name: "Aaron Ouyang",
  url: siteUrl,
  jobTitle: "Software Engineer",
  worksFor: { "@type": "Organization", name: "RAVL", url: "https://www.ravl.io/" },
  alumniOf: { "@type": "CollegeOrUniversity", name: "Queen's University", url: "https://www.queensu.ca/" },
  sameAs: [
    "https://github.com/aaronouyang",
    "https://www.linkedin.com/in/aaronletianouyang",
    "https://www.youtube.com/@aaron_ouyang",
    "https://aaronouyang.artstation.com/",
  ],
};

export default function HomePage() {
  return (
    <SiteShell className="about-page">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(personJsonLd).replace(/</g, "\\u003c") }}
      />
      <h1 className="name-title"><span>Aaron</span><span>Ouyang</span></h1>
      <div className="about-index">
        <section className="bio-section">
          <h2>currently</h2>
          <ul className="bio-list">
            <li>
              engineer @{" "}
              <Link
                href="https://www.ravl.io/"
                target="_blank"
                rel="noreferrer"
                className="text-link"
              >
                RAVL
              </Link>
            </li>
            <li>
              founder @{" "}
              <Link
                href="https://www.noctia.ca/"
                target="_blank"
                rel="noreferrer"
                className="text-link"
              >
                Noctia
              </Link>
            </li>
            <li>
              building{" "}
              <Link
                href="https://mergeglass.dev/"
                target="_blank"
                rel="noreferrer"
                className="text-link"
              >
                MergeGlass
              </Link>
              , the Git client I always dreamed of
            </li>
          </ul>
        </section>

        <section className="bio-section">
          <h2>previously</h2>
          <ul className="bio-list">
            <li>
              CS @{" "}
              <Link
                href="https://www.queensu.ca/"
                target="_blank"
                rel="noreferrer"
                className="text-link"
              >
                Queen&apos;s
              </Link>
            </li>
            <li>
              built{" "}
              <Link
                href="https://dpad.quest/"
                target="_blank"
                rel="noreferrer"
                className="text-link"
              >
                DPAD
              </Link>
            </li>
            <li>
              software engineer @{" "}
              <Link
                href="https://miedu.ca/"
                target="_blank"
                rel="noreferrer"
                className="text-link"
              >
                Mi Education
              </Link>
            </li>
            <li>
              3D designer @{" "}
              <Link
                href="https://iyk.app"
                target="_blank"
                rel="noreferrer"
                className="text-link"
              >
                IYK
              </Link>
            </li>
          </ul>
        </section>
      </div>
    </SiteShell>
  );
}
