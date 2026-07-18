import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Proxies /api to FastAPI so the browser sees one origin -- the httpOnly
    // session cookie set on login stays same-origin in dev, matching how the
    // production nginx deployment also proxies /api alongside the built assets.
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
