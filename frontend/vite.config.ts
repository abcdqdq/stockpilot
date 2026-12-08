import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8765' } },
  build: { rollupOptions: { output: { manualChunks(id) {
    if (id.includes('/node_modules/')) {
      if (id.includes('/d3-') || id.includes('/victory-vendor/')) return 'chart-math';
      if (id.includes('/recharts/')) return 'charts';
      if (id.includes('/react/') || id.includes('/react-dom/') || id.includes('/scheduler/')) return 'react-vendor';
    }
  } } } }
});
