import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { loadEnvFile } from 'node:process'
import { fileURLToPath } from 'node:url'

const envFile = fileURLToPath(new URL('./.env', import.meta.url))
if (existsSync(envFile)) loadEnvFile(envFile)

const frontend = new URL('../frontend/', import.meta.url)
const vite = new URL('node_modules/vite/bin/vite.js', frontend)
if (!existsSync(vite)) {
  console.error('Сначала выполните npm ci в папке frontend.')
  process.exit(1)
}

// Vite собирает тот же интерфейс и записывает результат в mobile/dist.
const result = spawnSync(process.execPath, [
  fileURLToPath(vite), 'build', '--mode', 'mobile', '--outDir', '../mobile/dist', '--emptyOutDir',
], { cwd: fileURLToPath(frontend), stdio: 'inherit' })
if (result.error) throw result.error
process.exitCode = result.status ?? 1
