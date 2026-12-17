import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => {
  const isMobileTest = mode === 'mobile-test'
  const isOnlineTest = mode === 'mobile-online'
  const isMobile = mode === 'mobile' || isMobileTest || isOnlineTest
  const env = loadEnv(mode, process.cwd(), '')
  if (isMobileTest && env.VITE_API_URL !== 'http://localhost:8000/api') {
    throw new Error('Тестовая Android-сборка использует только http://localhost:8000/api')
  }
  if (isMobile && !isMobileTest && !/^https:\/\/[^/?#]+(?:\/[^?#]*)?$/i.test(env.VITE_API_URL || '')) {
    throw new Error('Для мобильной сборки укажите HTTPS-адрес API в VITE_API_URL')
  }
  const proxy = { '/api': env.API_PROXY_TARGET || 'http://127.0.0.1:8000' }
  return {
    plugins: [vue()],
    base: isMobile ? './' : '/',
    define: { __MOBILE__: JSON.stringify(isMobile), __MOBILE_TEST__: JSON.stringify(isMobileTest || isOnlineTest) },
    server: { proxy },
    preview: { proxy },
  }
})
