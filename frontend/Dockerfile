FROM node:20-alpine AS build

WORKDIR /frontend

ARG VITE_BACKEND_HTTP_URL=http://localhost:8000
ARG VITE_BACKEND_WS_URL=ws://localhost:8000/query
ENV VITE_BACKEND_HTTP_URL=$VITE_BACKEND_HTTP_URL
ENV VITE_BACKEND_WS_URL=$VITE_BACKEND_WS_URL

COPY frontend/package.json /frontend/package.json
RUN npm install

COPY frontend /frontend
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /frontend/dist /usr/share/nginx/html
EXPOSE 80
