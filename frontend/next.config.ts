import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  // Compression would hold back streamed words until a buffer fills.
  compress: false,
};

export default config;
