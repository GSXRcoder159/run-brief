import { defineConfig, devices } from '@playwright/test';

// Tests run against the static build in web/dist (run `npm run build` in web/ first).
export default defineConfig({
  testDir: '.',
  fullyParallel: true,
  reporter: [['list']],
  use: { baseURL: 'http://localhost:4173/', ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } },
  webServer: { command: 'npm --prefix .. run preview', url: 'http://localhost:4173/', reuseExistingServer: true, timeout: 30_000 },
});
