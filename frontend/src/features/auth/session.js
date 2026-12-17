import { ref } from 'vue'
import { request, setApiSession } from '../../shared/api'

const storageKey = 'calendar-token'
const profile = ref(null)
const checking = ref(false)
const sessionError = ref('')

function canModerate(person) {
  return person?.role === 'MODERATOR' || person?.role === 'ADMIN'
}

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
    await refreshProfile()
  } catch (error) {
    if (error.status !== 401) sessionError.value = error.message
  } finally {
    checking.value = false
  }
}

async function refreshProfile() {
  const token = localStorage.getItem(storageKey)
  if (!token) return
  const person = await request('/auth/me')
  if (token !== localStorage.getItem(storageKey)) return
  const previous = profile.value
  if (!previous || previous.id !== person.id || previous.role !== person.role || previous.full_name !== person.full_name) {
    profile.value = person
  }
}

async function signIn(type, credentials) {
  const data = await request(`/auth/${type}`, { method: 'POST', body: credentials, publicRequest: true })
  localStorage.setItem(storageKey, data.token)
  setApiSession(data.token, clearSession)
  profile.value = data.profile
  sessionError.value = ''
}

export { canModerate, checking, clearSession, profile, refreshProfile, restoreSession, sessionError, signIn }
