import SiteShell from "../components/SiteShell";
import { threeD } from "../content";

export const metadata = {
  title: "3D",
  description:
    "3D design work by Aaron Ouyang, with links to his professional portfolio and ArtStation.",
  alternates: { canonical: "/3d" },
};

export default function ThreeDPage() {
  return (
    <SiteShell title="3D Work">
      <div className="art-page">
        <section className="page-intro">
          <p>{threeD.intro}</p>
        </section>

        <section className="art-note">
          <h2 className="section-title">Coming soon</h2>
          <p className="art-description">{threeD.note}</p>
          {threeD.links.map(({ label, href }) => (
            <a key={href} href={href} target="_blank" rel="noreferrer" className="art-link text-link">
              {label}
            </a>
          ))}
        </section>
      </div>
    </SiteShell>
  );
}
