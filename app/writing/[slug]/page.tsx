import Link from "next/link";
import { notFound } from "next/navigation";
import Markdown from "react-markdown";
import SiteShell from "../../components/SiteShell";
import { posts } from "../posts";
import styles from "../writing.module.css";

type Props = { params: Promise<{ slug: string }> };

export const dynamicParams = false;
export function generateStaticParams() {
  return posts.map(({ slug }) => ({ slug }));
}

async function getPost(params: Props["params"]) {
  const { slug } = await params;
  return posts.find((post) => post.slug === slug) ?? notFound();
}

export async function generateMetadata({ params }: Props) {
  const { title, description, slug, date } = await getPost(params);
  return {
    title, description,
    alternates: { canonical: `/writing/${slug}` },
    openGraph: { type: "article", title, description, publishedTime: date },
  };
}

export default async function Article({ params }: Props) {
  const { title, date, displayDate, body } = await getPost(params);
  return (
    <SiteShell className={styles.writing}>
      <article className={styles.article}>
        <time dateTime={date}>{displayDate}</time>
        <h1 className="page-title">{title}</h1>
        <div className={styles.body}><Markdown>{body}</Markdown></div>
        <Link className={styles.back} href="/writing">← Back to writing</Link>
      </article>
    </SiteShell>
  );
}
