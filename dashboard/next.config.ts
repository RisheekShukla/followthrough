import type { NextConfig } from "next";

// Where this server reaches the API. Browsers never call the API directly: they call
// /api/v1/... here, and it is passed on with the session cookie.
const api = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

const config: NextConfig = {
  poweredByHeader: false,
  // A self-contained server for the production image (dashboard/Dockerfile).
  output: "standalone",
  async rewrites() {
    // Only the management API is exposed, not the public tracking routes.
    return [{ source: "/api/v1/:path*", destination: `${api}/v1/:path*` }];
  },
};

export default config;
