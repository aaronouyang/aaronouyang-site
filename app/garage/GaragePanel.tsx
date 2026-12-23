import type { MouseEvent, ReactNode } from "react";
import { bio, footerLinks, oledIntro, projects, threeD } from "../content";
import OledChecker from "../oled/OledChecker";
import OledExplainer from "../oled/OledExplainer";
import { siteUrl } from "../site";
import type { Video } from "../videos/data";
import { SECTIONS, type SectionId } from "./types";

/** A post with its body already rendered on the server, so the garage needs no Markdown parser. */
export type GaragePost = { slug: string; title: string; date: string; displayDate: string; body: ReactNode };

type Props = {
  id: SectionId;
  /** What is open within this section: a post's slug, "oled", or null for the section itself. */
  detail: string | null;
  posts: GaragePost[];
  videos: Video[];
  onDetail: (detail: string | null) => void;
  onSection: (id: SectionId) => void;
  onClose: () => void;
};

function Arrow() {
  return (
    <svg className="project-link-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
      <path d="M5 19 19 5M5 5h14v14" />
    </svg>
  );
}

/** Where each plain page's content is found in the garage. */
const PLACES: Record<string, { section: SectionId; detail?: string }> = {
  "/": { section: "about" },
  "/projects": { section: "projects" },
  "/oled": { section: "projects", detail: "oled" },
  "/writing": { section: "writing" },
  "/videos": { section: "videos" },
  "/3d": { section: "three" },
};

/** The place in the garage for a link to this site, or null for a link that leaves it. */
function placeFor(href: string, posts: GaragePost[]) {
  const url = new URL(href, siteUrl);
  if (url.hostname.replace(/^www\./, "") !== new URL(siteUrl).hostname.replace(/^www\./, "")) return null;
  const path = url.pathname.replace(/(.)\/$/, "$1");
  const post = posts.find((p) => path === `/writing/${p.slug}`);
  return post ? { section: "writing" as const, detail: post.slug } : PLACES[path] ?? null;
}

/**
 * The card a section is read from. Nothing in here may link to a page of this site: that would drop
 * the visitor into the plain version. Links either leave the site in a new tab or open within the card.
 */
export default function GaragePanel({ id, detail, posts, videos, onDetail, onSection, onClose }: Props) {
  const section = SECTIONS.find((s) => s.id === id)!;
  const post = id === "writing" ? posts.find((p) => p.slug === detail) : undefined;
  const oled = id === "projects" && detail === "oled";
  const open = !!post || oled;
  const title = post?.title ?? (oled ? "OLED Wallpaper Checker" : id === "about" ? "Aaron Ouyang" : section.title);

  const goTo = (place: { section: SectionId; detail?: string }) => {
    onSection(place.section);
    if (place.detail) onDetail(place.detail);
  };
  // Posts can link to other pages of this site; go to the object instead of the page.
  const followInside = (event: MouseEvent) => {
    const href = (event.target as HTMLElement).closest("a")?.getAttribute("href");
    const place = href ? placeFor(href, posts) : null;
    if (!place) return;
    event.preventDefault();
    goTo(place);
  };

  return (
    <section className="garage-panel" data-garage-panel aria-label={title}>
      <div className="garage-panel-head" data-detail={open}>
        <div>
          {open ? (
            <button type="button" className="garage-back" onClick={() => onDetail(null)} autoFocus>
              back to {section.label}
            </button>
          ) : (
            <p className="garage-panel-kicker">{section.object}</p>
          )}
          <h2>{title}</h2>
        </div>
        <button type="button" className="garage-close" onClick={onClose}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <path d="M5 5l14 14M19 5 5 19" />
          </svg>
          <span className="sr-only">Close and go back to the garage</span>
        </button>
      </div>

      {/* Keyed so opening or leaving a post starts at the top. */}
      <div className="garage-panel-body" key={detail ?? "section"}>
        {post && (
          <article className="garage-article" onClick={followInside}>
            <time dateTime={post.date}>{post.displayDate}</time>
            {post.body}
          </article>
        )}

        {oled && (
          <div className="garage-tool">
            <p className="garage-lede">{oledIntro}</p>
            <OledChecker />
            <OledExplainer />
          </div>
        )}

        {id === "about" && (
          <>
            {bio.map((section) => (
              <section key={section.heading} className="garage-bio">
                <h3>{section.heading}</h3>
                <ul>
                  {section.items.map((item) => (
                    <li key={item.href}>
                      {item.before}
                      <a href={item.href} target="_blank" rel="noreferrer" className="text-link">
                        {item.link}
                      </a>
                      {item.after}
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </>
        )}

        {id === "contact" && (
          <>
            <p className="garage-lede">The quickest ways to reach me, and where the rest of my work lives.</p>
            <nav aria-label="Social and contact links" className="garage-links garage-links-stack">
              {footerLinks.map(({ href, label }) => (
                <a
                  key={href}
                  href={href}
                  target={href.startsWith("mailto:") ? undefined : "_blank"}
                  rel={href.startsWith("mailto:") ? undefined : "noreferrer"}
                >
                  {label}
                </a>
              ))}
            </nav>
          </>
        )}

        {id === "projects" && !oled && (
          <div className="garage-list">
            {projects.map((project) => {
              const place = placeFor(project.href, posts);
              return (
              <article key={project.title} className="garage-entry">
                <h3>
                  {place ? (
                    <button type="button" className="garage-open" onClick={() => goTo(place)}>
                      {project.title}
                    </button>
                  ) : (
                    <a href={project.href} target="_blank" rel="noreferrer">
                      {project.title}{"\u00a0"}
                      <Arrow />
                    </a>
                  )}
                </h3>
                <p>{project.description}</p>
              </article>
              );
            })}
          </div>
        )}

        {id === "writing" && !post && (
          <ul className="garage-posts">
            {posts.map((item) => (
              <li key={item.slug}>
                <button type="button" onClick={() => onDetail(item.slug)}>
                  <span className="garage-post-title">{item.title}</span>
                  <time dateTime={item.date}>{item.displayDate}</time>
                </button>
              </li>
            ))}
          </ul>
        )}

        {id === "videos" && (
          <>
            <p className="garage-lede">
              Sometimes I make videos about art or philosophy or . . . other things. Honestly I have a hard
              time pinning down what <em>exactly</em> these videos are about.
            </p>
            <div className="garage-videos">
              {videos.map((video) => (
                <a key={video.href} href={video.href} target="_blank" rel="noreferrer" className="garage-video">
                  <span className="garage-video-image">
                    {/* Loaded straight from the video host: these are small and only requested when the card opens. */}
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={video.thumbnail.replace("maxresdefault", "mqdefault")} alt="" loading="lazy" />
                  </span>
                  <span className="garage-video-title">{video.title}</span>
                </a>
              ))}
            </div>
          </>
        )}

        {id === "three" && (
          <>
            <p className="garage-lede">{threeD.intro}</p>
            <p className="garage-note">{threeD.note}</p>
            <div className="garage-stack">
              {threeD.links.map((link) => (
                <a key={link.href} href={link.href} target="_blank" rel="noreferrer" className="text-link">
                  {link.label}
                </a>
              ))}
            </div>
          </>
        )}
      </div>

    </section>
  );
}
