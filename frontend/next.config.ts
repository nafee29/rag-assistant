import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  // Compression would hold back streamed words until a buffer fills.
  compress: false,
  // The browser only ever talks to this site, so the API needs no cross-origin access.
  async rewrites() {
    const api = process.env.API_URL ?? "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${api}/:path*` }];
  },
};

export default config;
