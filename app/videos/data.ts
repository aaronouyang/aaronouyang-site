import { videoLinks } from "../content";

export type Video = { href: string; thumbnail: string; title: string };

function getYouTubeVideoId(href: string) {
  try {
    const url = new URL(href);

    if (url.hostname === "youtu.be") {
      return url.pathname.split("/").filter(Boolean)[0];
    }

    if (url.pathname.startsWith("/shorts/") || url.pathname.startsWith("/embed/")) {
      return url.pathname.split("/").filter(Boolean)[1];
    }

    return url.searchParams.get("v");
  } catch {
    return null;
  }
}

function getYouTubeThumbnail(href: string) {
  const videoId = getYouTubeVideoId(href);

  if (!videoId) {
    return null;
  }

  return `https://i.ytimg.com/vi/${videoId}/maxresdefault.jpg`;
}

async function getYouTubeTitle(href: string) {
  try {
    const response = await fetch(
      `https://www.youtube.com/oembed?url=${encodeURIComponent(
        href,
      )}&format=json`,
      { next: { revalidate: 86400 } },
    );

    if (!response.ok) {
      return "YouTube video";
    }

    const data = (await response.json()) as { title?: string };
    return data.title || "YouTube video";
  } catch {
    return "YouTube video";
  }
}

export async function getVideos(): Promise<Video[]> {
  return (
    await Promise.all(
      videoLinks.map(async (href) => ({
        href,
        thumbnail: getYouTubeThumbnail(href),
        title: await getYouTubeTitle(href),
      })),
    )
  ).filter((video): video is Video => Boolean(video.thumbnail));
}
