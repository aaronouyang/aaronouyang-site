import Link from "next/link";
import type { ReactNode } from "react";
import SiteNav from "./SiteNav";
import GarageLink from "./GarageLink";
import ThemeToggle from "./ThemeToggle";
import { footerLinks } from "../content";

type SiteShellProps = {
  title?: string;
  className?: string;
  children: ReactNode;
};

export default function SiteShell({ title, className = "", children }: SiteShellProps) {
  return (
    <div className={`site-frame ${className}`}>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="site-header">
        <Link href="/" className="site-name">Aaron Ouyang</Link>
        <GarageLink />
        <ThemeToggle />
        <SiteNav />
      </header>
      <main id="main-content" className="site-main" tabIndex={-1}>
        {title && <h1 className="page-title">{title}</h1>}
        {children}
      </main>
      <footer className="site-footer">
        <p>{new Date().getFullYear()} © Aaron Ouyang</p>
        <nav aria-label="Social and contact links" className="footer-links">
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
      </footer>
    </div>
  );
}
