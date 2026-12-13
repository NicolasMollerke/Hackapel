import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // O MapLibre (1,1 MB) fica num arquivo só dele, baixado quando a primeira tela com mapa abre.
  build: { chunkSizeWarningLimit: 1100 },
})
