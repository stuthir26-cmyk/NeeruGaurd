import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the UI calls /api/... on its own origin and Vite forwards those
// requests to the FastAPI backend, so no CORS setup is needed. Point it at another
// backend with NEERUGUARD_API=http://host:port npm run dev.
declare const process: { env: Record<string, string | undefined> };
const apiTarget = process.env.NEERUGUARD_API ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
    },
  },
  preview: {
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
    },
  },
});
