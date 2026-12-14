import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The dev server forwards every /api call to the FastAPI backend on :8000,
// so the browser never hits CORS problems during development.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
})
