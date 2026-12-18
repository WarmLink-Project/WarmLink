import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Harness config for the maps module only. Root is this folder (frontend/src/maps).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { rollupOptions: { input: "demo/index.html" } },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/setup.js"],
    include: ["tests/**/*.test.{js,jsx}"],
  },
});
