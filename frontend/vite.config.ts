import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Same-origin in dev too, so the session cookie + CSRF flow matches production.
  // API_PROXY lets the API run on another port when 8000 is taken by another project.
  server: { proxy: { '/api': process.env.API_PROXY ?? 'http://localhost:8000' } },
})
