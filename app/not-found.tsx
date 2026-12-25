import Link from "next/link";
import SiteShell from "./components/SiteShell";

export const metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <SiteShell title="Nothing here">
      <p className="page-intro">
        That page doesn&apos;t exist, or it has moved. <Link href="/" className="text-link">Back to the start</Link>
      </p>
    </SiteShell>
  );
}
