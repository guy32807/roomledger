import type { NextConfig } from "next";

const API = process.env.API_URL ?? "http://127.0.0.1:8500";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  reactCompiler: true,
  // The browser calls /api on this origin and Next forwards it, so there is no CORS setup and the API can stay private.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};

export default nextConfig;
