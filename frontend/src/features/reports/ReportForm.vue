<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { Download } from '@lucide/vue'
import { displayPhone, useDirectory } from '../users/directory'
import ModalDialog from '../../shared/ModalDialog.vue'
import { request } from '../../shared/api'
import { saveFile } from './download'

const props = defineProps({ start: String, end: String })
const emit = defineEmits(['close', 'saved'])
const { people, loading, directoryError, loadPeople } = useDirectory()
const report = reactive({ type: 'all', start: props.start, end: props.end, userId: '' })
const busy = ref(false)
const error = ref('')
const dirty = computed(() => report.type !== 'all' || report.start !== props.start || report.end !== props.end)

onMounted(loadPeople)

async function submit() {
  error.value = ''
  if (report.end < report.start) {
    error.value = 'Конец периода должен быть не раньше начала.'
    return
  }
  busy.value = true
  try {
    const params = new URLSearchParams({ start: report.start, end: report.end })
    if (report.type === 'person') params.set('user_id', report.userId)
    const pdf = await request(`/reports/events.pdf?${params}`, { blob: true })
    await saveFile(pdf, `events-${report.start}-${report.end}.pdf`)
    emit('saved')
  } catch (failure) {
    error.value = failure.message || 'Не удалось сохранить PDF.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog v-slot="{ requestClose }" title="Отчётность" :busy="busy" :dirty="dirty" @close="$emit('close')">
    <form class="form-stack" @submit.prevent="submit">
      <label>Вид отчёта
        <select v-model="report.type" aria-label="Вид отчёта">
          <option value="all">Все мероприятия за период</option>
          <option value="person">Мероприятия по участнику</option>
        </select>
      </label>
      <div class="form-grid">
        <label>Дата начала<input v-model="report.start" type="date" required /></label>
        <label>Дата окончания<input v-model="report.end" type="date" required /></label>
      </div>
      <template v-if="report.type === 'person'">
        <label>
          Участник
          <select v-model="report.userId" aria-label="Участник" :disabled="loading || !people.length" required>
            <option value="" disabled>{{ loading ? 'Загружаем пользователей…' : 'Выберите по ФИО и номеру' }}</option>
            <option v-for="person in people" :key="person.id" :value="person.id">{{ person.full_name }} · {{ displayPhone(person.phone) }}</option>
          </select>
        </label>
        <p v-if="directoryError" class="form-error" role="alert">
          {{ directoryError }} <button type="button" class="text-button" @click="loadPeople">Повторить</button>
        </p>
        <p v-else-if="!loading && !people.length" class="form-note">В справочнике пока нет пользователей.</p>
      </template>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="requestClose">Отмена</button>
        <button class="button primary" :disabled="busy || (report.type === 'person' && !people.length)">
          <Download :size="18" />{{ busy ? 'Формируем…' : 'Сформировать PDF' }}
        </button>
      </div>
    </form>
  </ModalDialog>
</template>
