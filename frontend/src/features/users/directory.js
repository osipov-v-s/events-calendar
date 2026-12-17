import { ref } from 'vue'
import { request } from '../../shared/api'

export const roleLabels = { USER: 'Пользователь', MODERATOR: 'Модератор' }

export function displayPhone(phone) {
  return phone.replace(/^\+7(\d{3})(\d{3})(\d{2})(\d{2})$/, '+7 ($1) $2-$3-$4')
}

export function useDirectory() {
  const people = ref([])
  const loading = ref(false)
  const directoryError = ref('')
  async function loadPeople() {
    loading.value = true
    directoryError.value = ''
    try {
      people.value = await request('/users')
    } catch (error) {
      directoryError.value = error.message
    } finally {
      loading.value = false
    }
  }
  return { people, loading, directoryError, loadPeople }
}
