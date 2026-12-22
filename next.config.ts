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
