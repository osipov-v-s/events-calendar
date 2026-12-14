import { ref } from 'vue'
import { request, setApiSession } from '../../shared/api'

const storageKey = 'calendar-token'
const profile = ref(null)
const checking = ref(false)
const sessionError = ref('')

function clearSession() {
  localStorage.removeItem(storageKey)
  setApiSession('', clearSession)
  profile.value = null
}

async function restoreSession() {
  const token = localStorage.getItem(storageKey)
  if (!token) return
  checking.value = true
  sessionError.value = ''
  setApiSession(token, clearSession)
  try {
    profile.value = await request('/auth/me')
  } catch (error) {
    if (error.status !== 401) sessionError.value = error.message
  } finally {
    checking.value = false
  }
}

async function signIn(type, credentials) {
  const data = await request(`/auth/${type}`, { method: 'POST', body: credentials, publicRequest: true })
  localStorage.setItem(storageKey, data.token)
  setApiSession(data.token, clearSession)
  profile.value = data.profile
  sessionError.value = ''
}

export { checking, clearSession, profile, restoreSession, sessionError, signIn }
