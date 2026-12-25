import { videoLinks } from "../content";

export type Video = { href: string; id: string; title: string };

/** 320, 640 and 1280 wide. The middle one is 4:3 with bars; cropping to 16:9 takes them off. */
const STILLS = { small: "mqdefault", medium: "sddefault", large: "maxresdefault" };
export const still = (id: string, size: keyof typeof STILLS) => `https://i.ytimg.com/vi_webp/${id}/${STILLS[size]}.webp`;
export const stills = (id: string) => `${still(id, "small")} 320w, ${still(id, "medium")} 640w, ${still(id, "large")} 1280w`;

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
        id: getYouTubeVideoId(href),
        title: await getYouTubeTitle(href),
      })),
    )
  ).filter((video): video is Video => Boolean(video.id));
}
