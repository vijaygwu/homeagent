import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    allowedHosts: ["web"],
    proxy: {
      "/api": { target: "http://server:8000", changeOrigin: false },
    },
  },
  test: {
    environment: "jsdom",
    env: { TZ: "America/Los_Angeles" },
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["src/test/setup.ts"],
  },
});
