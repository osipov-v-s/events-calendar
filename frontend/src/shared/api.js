const baseUrl = (__MOBILE__ ? import.meta.env.VITE_API_URL : '/api').replace(/\/+$/, '')
let session = { token: '', onExpired: () => {} }

export function apiUrl(path) {
  return baseUrl + path
}

export function setApiSession(token, onExpired) {
  session = { token, onExpired }
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

export async function request(path, { method = 'GET', body, signal, publicRequest = false, blob = false } = {}) {
  const currentSession = session
  const headers = {}
  if (!publicRequest && currentSession.token) headers.Authorization = `Bearer ${currentSession.token}`
  const file = body instanceof Blob
  if (body != null) headers['Content-Type'] = file ? 'application/octet-stream' : 'application/json'

  let response
  try {
    response = await fetch(apiUrl(path), {
      method, headers, signal, cache: 'no-store',
      body: file ? body : body == null ? undefined : JSON.stringify(body),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('Не удалось связаться с сервером. Проверьте подключение и попробуйте ещё раз.', 0)
  }

  if (!response.ok) {
    if (response.status === 401 && !publicRequest && currentSession === session) currentSession.onExpired()
    const payload = await response.json().catch(() => null)
    const detail = payload?.detail
    const validation = Array.isArray(detail) && detail[0]?.msg?.startsWith('Value error, ') ? detail[0].msg.slice(13) : ''
    const message = typeof detail === 'string' ? detail : validation || (
      response.status === 422 ? 'Проверьте введённые данные.' : 'Сервер не смог выполнить запрос.'
    )
    throw new ApiError(message, response.status)
  }
  if (response.status === 204) return null
  return blob ? response.blob() : response.json()
}
