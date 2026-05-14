import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: {
    timeout: 5_000
  },
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure"
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] }
    }
  ],
  webServer: process.env.PERSONAFORGE_SKIP_PLAYWRIGHT_WEB_SERVER
    ? undefined
    : [
        {
          command:
            "D:\\Anaconda\\envs\\personaforge\\python.exe -m uvicorn personaforge.main:create_app --factory --host 127.0.0.1 --port 8000",
          url: "http://127.0.0.1:8000/health",
          reuseExistingServer: !process.env.CI,
          timeout: 120_000,
          env: {
            PERSONAFORGE_TEST_MODE: "1",
            PYTHONPATH: "../backend"
          }
        },
        {
          command: "node_modules\\.bin\\vite.cmd --host 127.0.0.1 --port 5173",
          url: "http://127.0.0.1:5173",
          reuseExistingServer: !process.env.CI,
          timeout: 120_000,
          env: {
            VITE_API_BASE_URL: "http://127.0.0.1:8000"
          }
        }
      ]
});
