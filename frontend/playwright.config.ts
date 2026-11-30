import { defineConfig, devices } from '@playwright/test'

const studentEmail = 'browser-student@example.com'
const studentPassword = 'browser-password-123'

// Ports are overridable so e2e can run next to other local projects (or a native Postgres on 5432).
const apiPort = process.env.E2E_API_PORT ?? '8000'
const webPort = process.env.E2E_WEB_PORT ?? '5173'
const webOrigin = `http://127.0.0.1:${webPort}`
// PW_CHANNEL=chrome reuses the installed Google Chrome instead of Playwright's bundled Chromium.
const channel = process.env.PW_CHANNEL

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: webOrigin,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], channel } },
    { name: 'mobile', use: { ...devices['Pixel 7'], channel } },
  ],
  webServer: [
    {
      command: `uv run alembic upgrade head && uv run python -m app.seed && uv run uvicorn app.main:app --host 127.0.0.1 --port ${apiPort}`,
      cwd: '../backend',
      url: `http://127.0.0.1:${apiPort}/api/health`,
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        DATABASE_URL: process.env.E2E_DATABASE_URL ?? 'postgresql+psycopg://chapterlab:chapterlab@localhost:5432/chapterlab_e2e',
        PROVIDER_MODE: 'stub',
        AGENT_BRIDGE_URL: '',
        SOURCE_MODE: 'stub',
        SOURCE_SEARCHES_PER_HOUR: '1000',
        // Every spec signs in as the same student; the hourly cap is covered by backend tests.
        GENERATIONS_PER_HOUR: '100',
        COOKIE_SECURE: 'false',
        PUBLIC_ORIGIN: webOrigin,
        SEED_STUDENT_EMAIL: studentEmail,
        SEED_STUDENT_PASSWORD: studentPassword,
        SEED_ADMIN_EMAIL: 'browser-admin@example.com',
        SEED_ADMIN_PASSWORD: studentPassword,
        SEED_STUDENT2_EMAIL: '',
        SEED_STUDENT2_PASSWORD: '',
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${webPort} --strictPort --bypass-lock`,
      url: webOrigin,
      reuseExistingServer: false,
      env: { API_PROXY: `http://127.0.0.1:${apiPort}` },
    },
  ],
})
