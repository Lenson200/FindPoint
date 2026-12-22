import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    const route =
      process.env.NEXT_PUBLIC_ADMIN_ROUTE ||
      "/findpoint-ops-744111c5934cd4da99504b2b";
    const preordersBackend =
      process.env.PREORDERS_BACKEND_URL ||
      "https://findpoint-api-64556029925.me-central1.run.app";
    return [
      { source: route, destination: "/operations" },
      {
        source: "/customer/preorders/:path*",
        destination: `${preordersBackend}/customer/preorders/:path*`,
      },
      {
        source: "/preorders/:path*",
        destination: `${preordersBackend}/preorders/:path*`,
      },
    ];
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
