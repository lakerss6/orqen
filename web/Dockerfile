FROM node:22-alpine AS build
WORKDIR /app/web
RUN corepack enable
COPY web/package.json web/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY web/ ./
COPY src/orqen/ /app/src/orqen/
COPY examples/local_tools.py examples/support_triage.py examples/support_cases.json /app/examples/
RUN pnpm build

FROM nginxinc/nginx-unprivileged:alpine
COPY --from=build /app/web/out /usr/share/nginx/html
EXPOSE 8080
