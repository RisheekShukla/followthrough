# Production image for the dashboard (used by deploy/docker-compose.prod.yml).
FROM node:22-slim AS build
WORKDIR /dash
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Where the dashboard reaches the API inside the deployment. It is fixed into the build
# because the /api/v1 pass-through route is computed at build time.
ARG API_INTERNAL_URL=http://api:8000
ENV API_INTERNAL_URL=$API_INTERNAL_URL NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-slim
WORKDIR /dash
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build --chown=node:node /dash/.next/standalone ./
COPY --from=build --chown=node:node /dash/.next/static ./.next/static
USER node
EXPOSE 3000
CMD ["node", "server.js"]
