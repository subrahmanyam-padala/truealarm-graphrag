import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const target = env.VITE_API_TARGET || 'http://127.0.0.1:8001'
  const base = env.VITE_API_BASE || '/api'
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(target) || !/^\/[a-zA-Z0-9_-]+$/.test(base))
    throw new Error('Use a local API target and a single path prefix')
  const server = {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    cors: false,
    proxy: {
      [base]: { target, changeOrigin: true, rewrite: (path: string) => path.slice(base.length) },
    },
  }
  return {
    plugins: [react(), tailwindcss()],
    server,
    preview: server,
    resolve: {
      alias: { '@': new URL('./src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1') },
    },
    optimizeDeps: { include: ['react-pdf', 'cytoscape', 'recharts'] },
  }
})
