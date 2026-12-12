import type { NextConfig } from "next"

const config: NextConfig = {
  devIndicators: false,
  reactStrictMode: true,
  output: process.env.PM_STANDALONE === "1" ? "standalone" : undefined,
  poweredByHeader: false,
  experimental: { cpus: 3 },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          {
            key: "Content-Security-Policy",
            value:
              "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'" +
              (process.env.NODE_ENV === "development" ? " 'unsafe-eval'; connect-src 'self' ws:" : ""),
          },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ]
  },
}
export default config
