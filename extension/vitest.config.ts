import { defineConfig } from "vitest/config";

export default defineConfig({
  test: { environment: "jsdom", include: ["tests/**/*.test.ts"] },
  define: {
    __API_BASE__: JSON.stringify("https://track.example.test"),
    __DASHBOARD_BASE__: JSON.stringify("https://app.example.test"),
  },
});
