import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [
    vue(),
    vueDevTools(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.ico', 'icon.svg', 'offline.html'],
      manifest: {
        name: 'ระบบควบคุมหลอดไฟ',
        short_name: 'Light Control',
        description: 'ควบคุมและติดตามหลอดไฟผ่าน MQTT',
        theme_color: '#0F2A20',
        background_color: '#0F2A20',
        display: 'standalone',
        scope: '/',
        start_url: '/',
        icons: [
          {
            src: '/icon.svg',
            sizes: 'any',
            type: 'image/svg+xml',
            purpose: 'any',
          },
          {
            src: '/icon.svg',
            sizes: 'any',
            type: 'image/svg+xml',
            purpose: 'maskable',
          },
        ],
      },
      workbox: {
        // navigateFallback is an app-shell route: it answers EVERY navigation with that file,
        // so pointing it at offline.html showed the offline page on every reload. Go to the
        // network for pages and fall back to the precached offline.html only when that fails.
        navigateFallback: null,
        runtimeCaching: [
          {
            urlPattern: ({ request }) => request.mode === 'navigate',
            handler: 'NetworkOnly',
            options: { precacheFallback: { fallbackURL: '/offline.html' } },
          },
        ],
      },
      devOptions: {
        // mock mode has no backend; a dev SW would cache/serve offline.html and mask the mock
        enabled: mode !== 'mock',
      },
    }),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    },
  },
  server: {
    host: true,
  },
}))
