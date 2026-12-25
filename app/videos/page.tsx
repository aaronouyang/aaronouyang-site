import SiteShell from "../components/SiteShell";
import { getVideos, still, stills } from "./data";

export const metadata = {
  title: "Videos",
  description:
    "Videos by Aaron Ouyang.",
  alternates: { canonical: "/videos" },
};

export default async function VideosPage() {
  const videos = await getVideos();

  return (
    <SiteShell title="Videos">
      <div className="video-page">
        <section className="page-intro">
          <p>
            Sometimes I make videos about art or philosophy or . . . other
            things. Honestly I have a hard time pinning down what{" "}
            <em>exactly</em> these videos are about.
          </p>
        </section>

        {videos.length > 0 ? (
          <div className="video-grid">
            {videos.map((video) => {
              return (
                <a
                  key={video.href}
                  href={video.href}
                  target="_blank"
                  rel="noreferrer"
                  className="video-entry"
                >
                  <div className="video-image">
                    {/* The host already serves these in every size, so they skip the site's own image optimiser. */}
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={still(video.id, "medium")}
                      srcSet={stills(video.id)}
                      sizes="(min-width: 1680px) 566px, (min-width: 1051px) 34vw, (min-width: 701px) calc(88vw - 200px), (min-width: 400px) 88vw, calc(100vw - 48px)"
                      alt=""
                      loading="lazy" // eager pictures would be fetched ahead from every page that links here
                    />
                  </div>
                  <div className="video-caption">
                    <h2>
                      {video.title}
                    </h2>
                  </div>
                </a>
              );
            })}
          </div>
        ) : null}
      </div>
    </SiteShell>
  );
}
