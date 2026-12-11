import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { offlineApp } from './pwa/build';

export default defineConfig({
  base: './',
  plugins: [react(), offlineApp()],
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
});
