import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const android = new URL('./android/', import.meta.url)
if (!existsSync(new URL('app/google-services.json', android))) {
  console.error('Добавьте Firebase-конфигурацию в android/app/google-services.json. См. mobile/README.md.')
  process.exit(1)
}

const windows = process.platform === 'win32'
const result = spawnSync(windows ? 'cmd.exe' : './gradlew', [
  ...(windows ? ['/d', '/c', 'gradlew.bat'] : []), ':app:assembleDebug',
], { cwd: fileURLToPath(android), stdio: 'inherit' })
if (result.error) throw result.error
process.exitCode = result.status ?? 1
