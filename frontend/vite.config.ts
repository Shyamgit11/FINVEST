import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { proxy: { '/api': process.env.API_PROXY ?? 'http://localhost:8000' } },
  preview: { proxy: { '/api': process.env.API_PROXY ?? 'http://localhost:8000' } },
  test: { environment: 'jsdom', globals: true, setupFiles: './src/test/setup.ts' },
})
