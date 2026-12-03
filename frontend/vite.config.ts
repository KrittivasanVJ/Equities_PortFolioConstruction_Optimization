import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// In development the API runs on port 8000 and Vite forwards /api to it, so the browser
// sees a single origin. In production VITE_API_URL points at the deployed API instead.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  test: {
    environment: "node",
  },
});
