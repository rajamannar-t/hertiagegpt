import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  timeout: 45000,
  use: {
    ...devices['Desktop Chrome'],
    baseURL: process.env.HERITAGE_E2E_URL || 'http://127.0.0.1:5173',
    trace: 'retain-on-failure',
    launchOptions: process.env.CHROMIUM_EXECUTABLE ? { executablePath: process.env.CHROMIUM_EXECUTABLE } : {},
  },
  reporter: 'list',
});
