import { defineConfig } from "@playwright/test";
const baseURL = "http://127.0.0.1:3174";
export default defineConfig({
  testDir: "tests/e2e",
  use: { baseURL },
  webServer: { command: "pnpm start -p 3174", url: baseURL },
});
