/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// API routes served by `reshelf serve`. In `npm run dev` they're proxied to a
// running server, so the GUI and API share an origin just like in production.
const API_ROUTES = ['/info', '/presets', '/fs', '/preview', '/apply', '/runs']
const API_TARGET = process.env.RESHELF_API ?? 'http://127.0.0.1:8765'

export default defineConfig({
  plugins: [react()],
  build: {
    // Built files are committed inside the Python package so installs don't need Node.
    outDir: '../src/reshelf/web',
    emptyOutDir: true,
  },
  server: {
    proxy: Object.fromEntries(API_ROUTES.map((route) => [route, { target: API_TARGET }])),
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
})
