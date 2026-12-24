import Link from "next/link";
import Markdown from "react-markdown";
import SiteShell from "./components/SiteShell";
import { bio } from "./content";
import GarageExperience from "./garage/GarageExperience";
import { getVideos } from "./videos/data";
import { posts } from "./writing/posts";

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
    "https://x.com/aaronouyang_",
    "https://aaronouyang.artstation.com/",
  ],
};

export default async function HomePage() {
  const videos = await getVideos();
  // Rendered here so posts can be read inside the garage without shipping a Markdown parser to it.
  const garagePosts = posts.map(({ slug, title, date, displayDate, body }) => ({
    slug, title, date, displayDate,
    body: (
      <Markdown
        components={{
          a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a>,
          // eslint-disable-next-line @next/next/no-img-element
          img: ({ src, alt }) => <img src={typeof src === "string" ? src : undefined} alt={alt ?? ""} loading="lazy" />,
        }}
      >
        {body}
      </Markdown>
    ),
  }));

  return (
    <>
      <SiteShell className="about-page">
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(personJsonLd).replace(/</g, "\\u003c") }}
        />
        <h1 className="name-title"><span>Aaron</span><span>Ouyang</span></h1>
        <div className="about-index">
          {bio.map((section) => (
            <section key={section.heading} className="bio-section">
              <h2>{section.heading}</h2>
              <ul className="bio-list">
                {section.items.map((item) => (
                  <li key={item.href}>
                    {item.before}
                    <Link href={item.href} target="_blank" rel="noreferrer" className="text-link">
                      {item.link}
                    </Link>
                    {item.after}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </SiteShell>
      {/* The 3D garage mounts over the page above, which stays as the plain fallback. */}
      <GarageExperience posts={garagePosts} videos={videos} />
    </>
  );
}
