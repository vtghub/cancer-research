# Multi-stage: build the static SPA, then serve it (and proxy /api) via nginx --
# the same same-origin-cookie setup as the Vite dev proxy, just for production.
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
