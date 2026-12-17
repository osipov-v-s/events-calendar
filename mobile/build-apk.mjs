import { spawnSync } from 'node:child_process'
import { copyFileSync, existsSync, mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

// Сборки без Firebase используют разные ID, чтобы локальные и рабочие сессии не смешивались.
const variant = process.argv.includes('--online') ? 'online' : process.argv.includes('--test') ? 'test' : null
const root = new URL('./', import.meta.url)
const project = new URL(variant ? `.android-${variant}/` : './', root)
const android = new URL('android/', project)
const windows = process.platform === 'win32'
const wrapper = new URL(windows ? 'gradlew.bat' : 'gradlew', android)

function run(command, args, cwd) {
  const result = spawnSync(command, args, { cwd: fileURLToPath(cwd), stdio: 'inherit' })
  if (result.error) throw result.error
  if (result.status !== 0) process.exit(result.status ?? 1)
}

if (variant) {
  const cap = new URL('node_modules/@capacitor/cli/bin/capacitor', root)
  if (!existsSync(cap)) {
    console.error('Сначала выполните npm --prefix mobile ci из корня проекта.')
    process.exit(1)
  }

  const template = new URL('test-android/', root)
  const config = variant === 'online' ? 'capacitor.online.json' : 'capacitor.config.json'
  mkdirSync(project, { recursive: true })
  copyFileSync(new URL(config, template), new URL('capacitor.config.json', project))
  copyFileSync(new URL('package.json', root), new URL('package.json', project))

  run(process.execPath, [fileURLToPath(new URL('build-web.mjs', root)), `--${variant}`], root)
  if (!existsSync(wrapper)) run(process.execPath, [fileURLToPath(cap), 'add', 'android'], project)

  if (variant === 'test') {
    const debug = new URL('app/src/debug/', android)
    mkdirSync(new URL('res/xml/', debug), { recursive: true })
    copyFileSync(new URL('AndroidManifest.xml', template), new URL('AndroidManifest.xml', debug))
    copyFileSync(new URL('calendar_test_network.xml', template), new URL('res/xml/calendar_test_network.xml', debug))
  }
  run(process.execPath, [fileURLToPath(cap), 'sync', 'android'], project)
} else if (!existsSync(new URL('app/google-services.json', android))) {
  console.error('Добавьте Firebase-конфигурацию в android/app/google-services.json. См. mobile/README.md.')
  process.exit(1)
}

run(windows ? 'cmd.exe' : './gradlew', [
  ...(windows ? ['/d', '/c', 'gradlew.bat'] : []), ':app:assembleDebug',
], android)

if (variant) {
  const output = new URL('output/', root)
  mkdirSync(output, { recursive: true })
  const apk = new URL(`calendar-${variant}-debug.apk`, output)
  copyFileSync(new URL('app/build/outputs/apk/debug/app-debug.apk', android), apk)
  console.log(`Тестовый APK готов: ${fileURLToPath(apk)}`)
}
