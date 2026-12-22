import Link from "next/link";
import { bio, footerLinks, projects, threeD } from "../content";
import type { Video } from "../videos/data";
import { SECTIONS, type SectionId } from "./types";

export type PostSummary = { slug: string; title: string; date: string; displayDate: string };

type Props = { id: SectionId; posts: PostSummary[]; videos: Video[]; onClose: () => void };

const external = (href: string) =>
  href.startsWith("http") ? { target: "_blank", rel: "noreferrer" } : {};

function Arrow() {
  return (
    <svg className="project-link-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
      <path d="M5 19 19 5M5 5h14v14" />
    </svg>
  );
}

export default function GaragePanel({ id, posts, videos, onClose }: Props) {
  const section = SECTIONS.find((s) => s.id === id)!;

  return (
    <section className="garage-panel" data-garage-panel aria-label={section.title} key={id}>
      <div className="garage-panel-head">
        <div>
          <p className="garage-panel-kicker">{section.object}</p>
          <h2>{id === "about" ? "Aaron Ouyang" : section.title}</h2>
        </div>
        <button type="button" className="garage-close" onClick={onClose}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <path d="M5 5l14 14M19 5 5 19" />
          </svg>
          <span className="sr-only">Close and go back to the garage</span>
        </button>
      </div>

      <div className="garage-panel-body">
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

        {id === "projects" && (
          <div className="garage-list">
            {projects.map((project) => (
              <article key={project.title} className="garage-entry">
                <h3>
                  <Link href={project.href} {...external(project.href)} className="project-title-link">
                    <span>
                      {project.title}{" "}
                      <Arrow />
                    </span>
                  </Link>
                </h3>
                <p>{project.description}</p>
              </article>
            ))}
          </div>
        )}

        {id === "writing" && (
          <ul className="garage-posts">
            {posts.map((post) => (
              <li key={post.slug}>
                <Link href={`/writing/${post.slug}`}>
                  <span className="garage-post-title">{post.title}</span>
                  <time dateTime={post.date}>{post.displayDate}</time>
                </Link>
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

      {section.href && id !== "about" && (
        <p className="garage-panel-foot">
          <Link href={section.href}>open this as a page</Link>
        </p>
      )}
    </section>
  );
}
