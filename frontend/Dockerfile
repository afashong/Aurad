FROM node:22-alpine AS builder

ARG VITE_API_BASE_URL=
ARG VITE_BACKEND_URL=
ARG VITE_APP_NAME=AURA
ARG VITE_ENV=production
ARG VITE_ADERM_URL=
ARG VITE_PRERAT_URL=
ARG VITE_FORMA_URL=
ARG VITE_ARAT_URL=

WORKDIR /app

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
# pnpm v9+ blocks native build scripts by default (ERR_PNPM_IGNORED_BUILDS).
# Install with --ignore-scripts to skip the guard, then rebuild only the two
# packages that actually need native compilation (@tailwindcss/oxide, esbuild).
RUN corepack enable pnpm && \
    pnpm install --frozen-lockfile --ignore-scripts && \
    pnpm rebuild @tailwindcss/oxide esbuild

COPY . .
RUN pnpm run build

FROM nginx:alpine

COPY --from=builder /app/dist /usr/share/nginx/html

COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
