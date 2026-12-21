import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Same Content-Security-Policy as nginx / Render, so `vite preview` behaves like production.
const CSP = [
  "default-src 'self'", "script-src 'self'", "style-src 'self' 'unsafe-inline'", "img-src 'self' data: blob:", "font-src 'self' data:",
  "connect-src 'self'", "frame-ancestors 'none'", "base-uri 'self'", "form-action 'self'", "object-src 'none'",
].join("; ");
const SECURITY_HEADERS = {
  "Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
  "Referrer-Policy": "strict-origin-when-cross-origin", "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
};
const proxy = { "/api": process.env.VITE_PROXY_TARGET || "http://localhost:8000" };

// In development the API runs on :8000; /api is proxied so the browser sees one origin.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy, headers: SECURITY_HEADERS },
  build: { outDir: "dist", sourcemap: false, chunkSizeWarningLimit: 1200 },
});
