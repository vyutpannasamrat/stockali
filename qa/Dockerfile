FROM stockali-frontend:latest

WORKDIR /qa

COPY package.json ./
RUN npm install --no-audit --no-fund && npx playwright install --with-deps chromium

COPY . .
