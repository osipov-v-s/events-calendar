import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => {
  const isMobile = mode === 'mobile'
  const env = loadEnv(mode, process.cwd(), '')
  if (isMobile && !/^https:\/\/[^/?#]+(?:\/[^?#]*)?$/i.test(env.VITE_API_URL || '')) {
    throw new Error('Для мобильной сборки укажите HTTPS-адрес API в VITE_API_URL')
  }
  const proxy = { '/api': env.API_PROXY_TARGET || 'http://127.0.0.1:8000' }
  return {
    plugins: [vue()],
    base: isMobile ? './' : '/',
    define: { __MOBILE__: JSON.stringify(isMobile) },
    server: { proxy },
    preview: { proxy },
  }
})
