import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { fileURLToPath } from 'url'

// https://vite.dev/config/
export default defineConfig({
  base: './',
  plugins: [react()],
  resolve: {
    alias: {
      // bookshelfRenderer imports three as "three165" — map to the installed three package.
      // fileURLToPath handles the Windows drive-letter correctly (no leading slash).
      three165: fileURLToPath(new URL('node_modules/three', import.meta.url)),
    },
  },
})
