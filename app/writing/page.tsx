import Link from "next/link";
import SiteShell from "../components/SiteShell";
import { posts } from "./posts";
import styles from "./writing.module.css";

export const metadata = { title: "Writing", description: "Writing by Aaron Ouyang.", alternates: { canonical: "/writing" } };

export default function Writing() {
  return (
    <SiteShell title="Writing" className={styles.writing}>
      <ul className={styles.list}>
        {posts.map(({ slug, title, date, displayDate }) => (
          <li key={slug}>
            <Link className={styles.row} href={`/writing/${slug}`}>
              <h2 className="project-title"><span>{title}</span></h2>
              <time dateTime={date}>{displayDate}</time>
            </Link>
          </li>
        ))}
      </ul>
    </SiteShell>
  );
}
