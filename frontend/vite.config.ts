/** Configure a localhost development server and proxy to FastAPI. */

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    // Avoid binding to 0.0.0.0 because the local demo lacks authentication and access controls.
    host: "127.0.0.1",
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
