# ADR-0002 | Foundation versions

Use Go 1.27.5, Python 3.12, uv 0.10.0, Node 22.21.0 and pnpm 9.15.9. The local Windows run uses GNU Make 4.3, Docker Engine 28.5.1 and Docker Compose 2.40.3. PyYAML 6.0.2 is used for plan verification. The image digests in Compose and the Go, Python and pnpm lockfiles identify exact builds. The local MinIO image comes from the archived Bitnami distribution because the upstream image is unavailable. Review image maintenance and vulnerabilities before any deployment. No model weights are loaded in WP01.

The generator uses sqlc 1.31.1. The lint target uses golangci-lint 2.16.0. The bootstrap tool checks pinned release archive digests for Windows and Linux AMD64 and macOS ARM64. The browser runner uses Playwright 1.66.0 and axe-core/playwright 4.14.1. Both pnpm projects use frozen installations. The standalone web and connected Docker builds use the same web dependency lock. The CI files pin external actions by commit.
