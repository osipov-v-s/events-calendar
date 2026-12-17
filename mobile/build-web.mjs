import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { loadEnvFile } from 'node:process'
import { fileURLToPath } from 'node:url'

const test = process.argv.includes('--test')
const online = process.argv.includes('--online')
const envFile = fileURLToPath(new URL('./.env', import.meta.url))
if (!test && existsSync(envFile)) loadEnvFile(envFile)

const frontend = new URL('../frontend/', import.meta.url)
const vite = new URL('node_modules/vite/bin/vite.js', frontend)
if (!existsSync(vite)) {
  console.error('Vite не установлен. Из корня проекта выполните npm --prefix frontend ci. При ошибке EPERM сначала остановите npm run dev.')
  process.exit(1)
}

const result = spawnSync(process.execPath, [
  fileURLToPath(vite), 'build',
  '--configLoader', 'native',
  '--mode', test ? 'mobile-test' : online ? 'mobile-online' : 'mobile',
  '--outDir', test ? '../mobile/.android-test/dist' : online ? '../mobile/.android-online/dist' : '../mobile/dist',
  '--emptyOutDir',
], {
  cwd: fileURLToPath(frontend),
  env: test ? { ...process.env, VITE_API_URL: 'http://localhost:8000/api' } : process.env,
  stdio: 'inherit',
})
if (result.error) throw result.error
process.exitCode = result.status ?? 1
