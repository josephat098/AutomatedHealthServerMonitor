# ==============================================================================
# Multi-stage Dockerfile for React Vite Production Build & Nginx Serving
# ==============================================================================
FROM node:20-alpine AS build

WORKDIR /app

COPY frontend/package.json ./
RUN npm install

COPY frontend/ ./
RUN npm run build

# Nginx Production Stage
FROM nginx:alpine

COPY --from=build /app/dist /usr/share/nginx/html
COPY deployment/nginx/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
