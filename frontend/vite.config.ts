import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  base: "./", // 相对路径，部署到 GitHub Pages 子路径(/仓库名/)也能正确加载资源
  server: { port: 5173 },
});
