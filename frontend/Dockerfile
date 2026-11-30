FROM node:24-slim

# Install trusted CA certificates and pnpm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/* && npm install -g pnpm

WORKDIR /app

# Install dependencies (include pnpm-workspace.yaml and .npmrc for approved build scripts)
COPY package.json pnpm-lock.yaml* pnpm-workspace.yaml* .npmrc* ./
RUN pnpm install --frozen-lockfile || pnpm install

COPY . .

EXPOSE 3000

CMD ["pnpm", "dev"]
