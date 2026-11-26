import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server on port 3000; API calls are proxied to the Flask backend.
const backend = process.env.VITE_BACKEND_URL || "http://localhost:5000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 3000,
    proxy: { "/api": backend, "/health": backend },
  },
});
