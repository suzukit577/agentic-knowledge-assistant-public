/** localhost限定の開発serverとFastAPI向けproxyを定義する */

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    // 認証・ACL未実装のlocal demoなので、LANへ公開する0.0.0.0は使わない
    host: "127.0.0.1",
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
