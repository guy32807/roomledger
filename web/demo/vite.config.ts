/** Builds the demo only. The app itself is built by Next: see next.config.ts. */
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { publicSite } from "./site";

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const ours = (name: string) => ({ find: name, replacement: at(`./next/${name.replace("next/", "")}`) });

export default defineConfig({
  root: at("."),
  publicDir: false,
  plugins: [react(), publicSite()],
  define: { "process.env.API_URL": '""' },
  resolve: {
    alias: [...["server-only", "next/headers", "next/navigation", "next/link", "next/form"].map(ours), { find: /^@\//, replacement: at("../") }],
  },
  worker: { format: "es" },
  build: { outDir: at("../dist"), emptyOutDir: true, target: "esnext" },
});
