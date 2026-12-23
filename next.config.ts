import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Lets a phone or headless browser on the LAN use the dev server:
  // ALLOWED_DEV_ORIGINS=192.168.1.20 npm run dev
  allowedDevOrigins: process.env.ALLOWED_DEV_ORIGINS?.split(","),
  async redirects() {
    return [
      { source: "/amoled", destination: "/oled", permanent: true },
      { source: "/about", destination: "/", permanent: true },
    ];
  },
  async headers() {
    return [
      // The garage asks for its files by bake (?v=...), so browsers can keep them for good.
      {
        source: "/garage/:file*",
        has: [{ type: "query", key: "v" }],
        headers: [{ key: "Cache-Control", value: "public, max-age=31536000, immutable" }],
      },
      { source: "/garage/basis/:file*", headers: [{ key: "Cache-Control", value: "public, max-age=604800" }] },
    ];
  },
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "i.ytimg.com",
      },
    ],
  },
};

export default nextConfig;
