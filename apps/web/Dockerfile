FROM node:22.21.0-bookworm-slim@sha256:f9f7f95dcf1f007b007c4dcd44ea8f7773f931b71dc79d57c216e731c87a090b AS builder
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 PM_STANDALONE=1
COPY package.json pnpm-lock.yaml ./
RUN corepack pnpm@9.15.9 install --frozen-lockfile
COPY . .
RUN corepack pnpm@9.15.9 build
FROM node:22.21.0-bookworm-slim@sha256:f9f7f95dcf1f007b007c4dcd44ea8f7773f931b71dc79d57c216e731c87a090b
WORKDIR /app
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
ENV NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3180
USER node
CMD ["node","server.js"]
