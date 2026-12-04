import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

// base './' so the build works from any static host or sub-path; data is fetched relative to the page.
// `make dev` sets RUNBRIEF_API to a `runbrief serve` it starts: the dev server then takes runs and actions from it,
// while web/src (and runbrief/words.json) reload on save. Without it, `npm run dev` shows the fixtures in web/public/runs.
export default defineConfig(({ mode }) => {
  const api = loadEnv(mode, '.', '').RUNBRIEF_API;
  return {
    base: './',
    plugins: [react()],
    server: {
      fs: { allow: ['..'] },
      ...(api ? { proxy: { '/api': api, '/runs': api } } : {}),
    },
    test: { include: ['src/**/*.test.ts'] }, // e2e/ is Playwright's, not vitest's
  };
});
