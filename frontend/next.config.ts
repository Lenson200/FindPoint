import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    const route =
      process.env.NEXT_PUBLIC_ADMIN_ROUTE ||
      "/findpoint-ops-744111c5934cd4da99504b2b";
    return [{ source: route, destination: "/operations" }];
  },
  images: {
    formats: ["image/avif", "image/webp"],
    remotePatterns: [
      { protocol: "https", hostname: "images.unsplash.com" },
      { protocol: "https", hostname: "**" },
    ],
  },
};

export default nextConfig;
