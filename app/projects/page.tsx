import SiteShell from "../components/SiteShell";
import Link from "next/link";
import { projects } from "../content";

export const metadata = {
  title: "Projects",
  description:
    `Projects by Aaron Ouyang, including ${projects.slice(0, 4).map((p) => p.title).join(", ")} and more.`,
  alternates: { canonical: "/projects" },
};

export default function ProjectsPage() {
  return (
    <SiteShell title="Projects">
      <div className="project-list">
        {projects.map((project) => (
          <article
            key={project.title}
            className="project-entry"
          >
            <h2 className="project-title">
              <Link
                href={project.href}
                target={project.href.startsWith("http") ? "_blank" : undefined}
                rel={project.href.startsWith("http") ? "noreferrer" : undefined}
                className="project-title-link"
              >
                <span>
                  {project.title}{"\u00a0"}
                  <svg className="project-link-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
                    <path d="M5 19 19 5M5 5h14v14" />
                  </svg>
                </span>
              </Link>
            </h2>
            <p className="project-description">{project.description}</p>
          </article>
        ))}
      </div>
    </SiteShell>
  );
}
