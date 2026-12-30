import { openSync, readSync, closeSync } from "node:fs";
import { join } from "node:path";
import Image from "next/image";
import Link from "next/link";
import Markdown from "react-markdown";
import { siteUrl } from "../site";

/** Width and height from the header of a WebP file, so the page can hold the space before the picture arrives. */
function webpSize(src: string) {
  if (!src.startsWith("/images/")) throw new Error(`${src}: pictures for posts belong in public/images`);
  const head = Buffer.alloc(30);
  // The folder is spelled out so that only it, not all of public, is shipped with the server code.
  const file = openSync(join(process.cwd(), "public", "images", src.slice("/images/".length)), "r");
  readSync(file, head, 0, 30, 0);
  closeSync(file);
  const kind = head.toString("latin1", 12, 16);
  if (kind === "VP8 ") return { width: head.readUInt16LE(26) & 0x3fff, height: head.readUInt16LE(28) & 0x3fff };
  if (kind === "VP8L") {
    const bits = head.readUInt32LE(21);
    return { width: (bits & 0x3fff) + 1, height: ((bits >> 14) & 0x3fff) + 1 };
  }
  if (kind === "VP8X") return { width: head.readUIntLE(24, 3) + 1, height: head.readUIntLE(27, 3) + 1 };
  throw new Error(`${src} is not a WebP file`);
}

/** A post's text. On its own page links behave as anywhere; on a card in the garage they open in a new tab. */
export default function PostBody({ body, inGarage = false }: { body: string; inGarage?: boolean }) {
  return (
    <Markdown
      components={{
        a: ({ href = "", children }) => {
          if (inGarage) return <a href={href} target="_blank" rel="noreferrer">{children}</a>;
          return href.startsWith(siteUrl) ? <Link href={href.slice(siteUrl.length) || "/"}>{children}</Link> : <a href={href}>{children}</a>;
        },
        img: ({ src, alt }) =>
          typeof src === "string" ? (
            <Image src={src} alt={alt ?? ""} {...webpSize(src)} sizes={inGarage ? "(min-width: 900px) 480px, 94vw" : "(min-width: 1100px) 700px, 94vw"} />
          ) : null,
      }}
    >
      {body}
    </Markdown>
  );
}
