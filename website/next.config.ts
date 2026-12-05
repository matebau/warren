import type { NextConfig } from "next";

// Content-Security-Policy, production only (dev needs eval for fast refresh).
// Next inlines many per-page, per-build scripts in statically rendered pages, so a hash-only script-src
// can't work without giving up static rendering (nonces need a dynamic proxy). 'unsafe-inline' for
// scripts is the honest trade-off for a static site that loads no third-party code; everything else is locked down.
const csp = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
  "upgrade-insecure-requests",
].join("; ");

const securityHeaders = [
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  ...(process.env.NODE_ENV === "production" ? [{ key: "Content-Security-Policy", value: csp }] : []),
];

const nextConfig: NextConfig = {
  // URLs that match no route (/fr, /en/nope) get app/global-not-found.tsx, a standalone page with its own <html lang>.
  // The root layout lives under [locale], so a plain root not-found has no lang.
  experimental: { globalNotFound: true },
  images: {
    formats: ["image/avif", "image/webp"],
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
