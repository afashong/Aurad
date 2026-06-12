import { fileURLToPath, URL } from 'node:url';
import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
  ],
  build: {
    chunkSizeWarningLimit: 650,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined;
          if (id.includes('/@mui/') || id.includes('/@emotion/')) return 'mui';
          if (id.includes('/@radix-ui/')) return 'radix';
          if (id.includes('/@tiptap/') || id.includes('/prosemirror-')) return 'editor';
          if (id.includes('/recharts/') || id.includes('/d3-')) return 'charts';
          if (id.includes('/react-dnd/') || id.includes('/react-dnd-html5-backend/') || id.includes('/dnd-core/')) {
            return 'dnd';
          }
          if (id.includes('/motion/') || id.includes('/framer-motion/')) return 'motion';
          if (id.includes('/lucide-react/') || id.includes('/react-syntax-highlighter/')) return 'visual-vendors';
          return 'vendor';
        },
      },
    },
  },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
});
