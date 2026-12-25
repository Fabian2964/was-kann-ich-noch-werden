import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "tests",
  testMatch: "*.e2e.js",
  use: { baseURL: "http://localhost:8130" },
  webServer: { command: "python3 -m http.server 8130 -d docs", port: 8130 },
  projects: [
    { name: "chromium", use: devices["Desktop Chrome"] },
    // WebKit läuft in GitHub Actions; lokal nur, wenn installiert.
    ...(process.env.CI ? [{ name: "webkit", use: devices["Desktop Safari"] }] : []),
  ],
});
