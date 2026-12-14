import { Capacitor, registerPlugin } from '@capacitor/core'
import { request } from '../../shared/api'

// Нативный модуль устанавливает Capacitor из mobile. Веб-SDK Firebase для WebView не нужен.
const FirebaseMessaging = registerPlugin('FirebaseMessaging')
const tokenKey = 'calendar-push-token'
const channelId = 'event-assignments'

export async function setupPush({ open, notify, isUser }) {
  let enabled = false
  let registration = Promise.resolve()

  function register(token) {
    registration = registration.catch(() => {}).then(async () => {
      if (!enabled || !isUser()) return
      await request('/push/device', { method: 'PUT', body: { token } })
      const previous = localStorage.getItem(tokenKey)
      localStorage.setItem(tokenKey, token)
      if (previous && previous !== token) {
        await request('/push/device/remove', { method: 'POST', body: { token: previous } }).catch(() => {})
      }
    })
    return registration
  }

  await FirebaseMessaging.addListener('tokenReceived', ({ token }) => {
    if (token) void register(token).catch(() => {})
  })
  await FirebaseMessaging.addListener('notificationActionPerformed', ({ notification }) => {
    if (notification.data?.event_id && notification.data?.date) open(notification.data)
  })
  await FirebaseMessaging.addListener('notificationReceived', ({ notification }) => {
    if (notification.data?.event_id && notification.data?.date) notify(notification.data)
  })

  return {
    async enable(prompt) {
      let { receive } = await FirebaseMessaging.checkPermissions()
      if (prompt && receive.startsWith('prompt')) ({ receive } = await FirebaseMessaging.requestPermissions())
      if (receive === 'denied' && prompt) {
        throw new Error('Разрешите уведомления для календаря в настройках телефона.')
      }
      if (receive !== 'granted' || !isUser()) return false
      if (Capacitor.getPlatform() === 'android') {
        await FirebaseMessaging.createChannel({
          id: channelId, name: 'Назначения на мероприятия', importance: 4, vibration: true,
        })
      }
      enabled = true
      const { token } = await FirebaseMessaging.getToken()
      await register(token)
      return enabled
    },
    async disable() {
      enabled = false
      await registration.catch(() => {})
      const token = localStorage.getItem(tokenKey)
      localStorage.removeItem(tokenKey)
      if (!token) return
      await Promise.allSettled([
        request('/push/device/remove', { method: 'POST', body: { token }, signal: AbortSignal.timeout(2500) }),
        FirebaseMessaging.deleteToken(),
      ])
    },
  }
}
