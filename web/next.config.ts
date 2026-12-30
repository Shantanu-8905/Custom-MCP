import type { NextConfig } from "next";

const demo = process.env.VERCEL ? "1" : (process.env.NEXT_PUBLIC_DEMO ?? "");

const nextConfig: NextConfig = {
  env: { NEXT_PUBLIC_DEMO: demo },
  devIndicators: false,
  poweredByHeader: false,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Content-Security-Policy", value: "frame-ancestors 'none'; object-src 'none'; base-uri 'self'" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
        ],
      },
    ];
  },
  async rewrites() {
    if (demo) return [];
    return [{ source: "/api/:path*", destination: "http://127.0.0.1:8000/:path*" }];
  },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
