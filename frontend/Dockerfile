FROM node:22-alpine AS build
WORKDIR /srv
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Where the site forwards /api requests. Next.js fixes this when it builds.
ARG API_URL=http://api:8000
RUN npm run build

FROM node:22-alpine
WORKDIR /srv
COPY --from=build /srv/.next/standalone ./
COPY --from=build /srv/.next/static ./.next/static
USER node
ENV HOSTNAME=0.0.0.0 PORT=3000
CMD ["node", "server.js"]
