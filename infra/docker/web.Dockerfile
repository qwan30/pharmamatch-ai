FROM node:22.21.0-bookworm-slim@sha256:f9f7f95dcf1f007b007c4dcd44ea8f7773f931b71dc79d57c216e731c87a090b AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 PM_STANDALONE=1
COPY package.json pnpm-lock.yaml ./
RUN corepack pnpm@9.15.9 install --frozen-lockfile
COPY . .
RUN corepack pnpm@9.15.9 build

FROM node:22.21.0-bookworm-slim@sha256:f9f7f95dcf1f007b007c4dcd44ea8f7773f931b71dc79d57c216e731c87a090b
WORKDIR /app
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3180 PHARMAMATCH_DEMO=0
USER 1000:1000
EXPOSE 3180
HEALTHCHECK --interval=30s --timeout=5s CMD ["node", "-e", "fetch('http://127.0.0.1:3180/login').then(r=>process.exit(r.ok?0:1))"]
CMD ["node", "server.js"]
