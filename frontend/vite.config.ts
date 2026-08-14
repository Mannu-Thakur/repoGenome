import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true
      },
      '/ws': {
        target: 'http://localhost:8000',
        ws: true
      }
    }
  },
  build: {
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-cytoscape': ['cytoscape', 'cytoscape-cose-bilkent', 'cytoscape-dagre'],
          'vendor-icons': ['lucide-react'],
          'vendor-react': ['react', 'react-dom', 'zustand']
        }
      }
    }
  }
});

