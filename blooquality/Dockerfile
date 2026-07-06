# Node lts at 26/03/2025 ver 22.x
FROM node:lts-alpine as builder
WORKDIR /app
# The project is with pnpm, so install it
RUN corepack enable && corepack prepare pnpm@latest --activate
# Copy package files
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY next.config.ts ./
# Install dependencies
RUN pnpm install --frozen-lockfile
# Copy all files
COPY . .
# NEXT_PUBLIC variables need to be know AT BUILDTIME so accept it there
# ARG NEXT_PUBLIC_BACKEND_URL
# ENV NEXT_PUBLIC_BACKEND_URL=$NEXT_PUBLIC_BACKEND_URL
# Build the Next.js application
RUN pnpm next build

# RUN the container
FROM node:lts-alpine
WORKDIR /app
RUN corepack enable && corepack prepare pnpm@latest --activate
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
#Install only runtime deps
RUN pnpm install --prod
# Copy the built Next.js app from the builder stage
COPY --from=builder /app/.next .next
COPY --from=builder /app/public public

EXPOSE 3000

# Start the application
CMD ["pnpm", "start"]