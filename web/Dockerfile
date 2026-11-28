# The web app (parakh-web). Build from the repo root: the /coverage page needs data/manifest.csv.
#   docker build -f web/Dockerfile -t parakh-web .     (or podman build)
# web/Dockerfile.dockerignore picks what reaches the build: web/'s source and data/manifest.csv.
# At run time it needs API_URL, GUEST_EMAIL and GUEST_PASSWORD (lib/api.ts).
FROM node:22-slim AS build
WORKDIR /app/web
# Dependencies first, alone: this layer is reused until package-lock.json changes.
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
# lib/manifest.ts reads ../data/manifest.csv, relative to the app's folder.
COPY data/manifest.csv /app/data/manifest.csv
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# output: "standalone" leaves a server with only the node_modules it uses; static files are copied beside it.
FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=8080
COPY --from=build --chown=node /app/web/.next/standalone ./
COPY --from=build --chown=node /app/web/.next/static ./.next/static
# Not root: the node image ships an unprivileged "node" user.
USER node
CMD ["node", "server.js"]
