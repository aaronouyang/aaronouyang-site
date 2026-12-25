import Link from "next/link";
import { notFound } from "next/navigation";
import SiteShell from "../../components/SiteShell";
import { siteName } from "../../site";
import PostBody from "../PostBody";
import { posts } from "../posts";
import styles from "../writing.module.css";

const shareImage = { url: "/opengraph-image.jpg", width: 1200, height: 630, alt: siteName };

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
    // Setting these replaces the site-wide ones, so the shared picture has to be named again.
    openGraph: { type: "article", siteName, title, description, publishedTime: date, url: `/writing/${slug}`, images: [shareImage] },
  };
}

export default async function Article({ params }: Props) {
  const { title, date, displayDate, body } = await getPost(params);
  return (
    <SiteShell className={styles.writing}>
      <article className={styles.article}>
        <time dateTime={date}>{displayDate}</time>
        <h1 className="page-title">{title}</h1>
        <div className={styles.body}><PostBody body={body} /></div>
        <Link className={styles.back} href="/writing">← Back to writing</Link>
      </article>
    </SiteShell>
  );
}
