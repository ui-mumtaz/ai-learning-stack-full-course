FROM node:24-alpine AS build
WORKDIR /code
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npx ng build --output-path dist/app

FROM nginx:1.30-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /code/dist/app/browser /usr/share/nginx/html
EXPOSE 80
