<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { request } from '../../shared/api'
import PeoplePicker from '../users/PeoplePicker.vue'
import { useDirectory } from '../users/directory'

const props = defineProps({ date: String })
const emit = defineEmits(['close', 'saved'])
const { people, loading, directoryError, loadPeople } = useDirectory()
const data = reactive({
  date: props.date, title: '', location: '', start_time: '', end_time: '',
  responsible_id: '', coorganizer_ids: [], description: '',
})
const busy = ref(false)
const error = ref('')
const dirty = computed(() => data.date !== props.date || Boolean(
  data.title || data.location || data.start_time || data.end_time
  || data.responsible_id || data.coorganizer_ids.length || data.description,
))
const otherPeople = computed(() => people.value.filter((person) => person.id !== data.responsible_id))

onMounted(loadPeople)
watch(() => data.responsible_id, (id) => {
  data.coorganizer_ids = data.coorganizer_ids.filter((userId) => userId !== id)
})

async function submit() {
  error.value = ''
  if (data.end_time <= data.start_time) {
    error.value = 'Время окончания должно быть позже времени начала.'
    return
  }
  busy.value = true
  try {
    const event = await request('/events', { method: 'POST', body: data })
    emit('saved', event)
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog v-slot="{ requestClose }" title="Новое мероприятие" :busy="busy" :dirty="dirty" @close="$emit('close')">
    <form class="form-stack" @submit.prevent="submit">
      <label>Название<input v-model.trim="data.title" placeholder="Например, собрание команды" maxlength="160" required /></label>
      <div class="form-grid event-schedule">
        <label>Дата<input v-model="data.date" type="date" required /></label>
        <label>Начало<input v-model="data.start_time" type="time" required /></label>
        <label>Окончание<input v-model="data.end_time" type="time" required /></label>
      </div>
      <label>Место проведения<input v-model.trim="data.location" placeholder="Например, кабинет 204" maxlength="240" required /></label>
      <div v-if="directoryError" class="form-error" role="alert">
        {{ directoryError }} <button type="button" class="text-button" @click="loadPeople">Повторить</button>
      </div>
      <p v-else-if="!loading && !people.length" class="form-note">Добавьте хотя бы одного пользователя, чтобы назначить ответственного.</p>
      <label>
        Ответственный
        <select v-model="data.responsible_id" :disabled="loading || !people.length" required>
          <option value="" disabled>{{ loading ? 'Загружаем пользователей…' : 'Выберите пользователя' }}</option>
          <option v-for="person in people" :key="person.id" :value="person.id">{{ person.full_name }}</option>
        </select>
      </label>
      <PeoplePicker v-model="data.coorganizer_ids" :people="otherPeople" :disabled="!people.length" />
      <label>Описание <span class="field-hint">по желанию</span><textarea v-model.trim="data.description" rows="3" maxlength="4000" /></label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="requestClose">Отмена</button>
        <button class="button primary" :disabled="busy || loading || !people.length">{{ busy ? 'Сохраняем…' : 'Создать мероприятие' }}</button>
      </div>
    </form>
  </ModalDialog>
</template>
