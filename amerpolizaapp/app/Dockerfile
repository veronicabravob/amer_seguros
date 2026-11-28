FROM node:22-alpine AS build
WORKDIR /srv/app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# VITE_API_URL is left unset: the SPA calls /api on its own origin.
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /srv/app/dist /usr/share/nginx/html
EXPOSE 80
