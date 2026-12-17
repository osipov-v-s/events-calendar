<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { CalendarDays, Clock3, MapPin, Pencil, UserRound, UsersRound } from '@lucide/vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { request } from '../../shared/api'
import { canModerate, profile } from '../auth/session'
import { dateLong, timeShort } from './dates'

const props = defineProps({ eventId: Number, eventTitle: String, now: String })
const emit = defineEmits(['close', 'edit', 'completion'])
const event = ref(null)
const error = ref('')
const busy = ref(false)
const saveError = ref('')
const canEdit = computed(() => canModerate(profile.value))
const canMark = computed(() => canEdit.value || profile.value?.id === event.value?.responsible?.id)
const started = computed(() => event.value && props.now >= `${event.value.date}T${timeShort(event.value.start_time)}`)
const controller = new AbortController()

onMounted(async () => {
  try {
    event.value = await request(`/events/${props.eventId}`, { signal: controller.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = failure.message
  }
})
onUnmounted(() => controller.abort())

async function changeCompletion(input) {
  busy.value = true
  saveError.value = ''
  try {
    const result = await request(`/events/${props.eventId}/completion`, {
      method: 'PUT', body: { is_held: input.checked },
    })
    event.value.is_held = result.is_held
    emit('completion', props.eventId, result.is_held)
  } catch (failure) {
    input.checked = event.value.is_held
    saveError.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog :title="event?.title || eventTitle || 'Мероприятие'" :busy="busy" @close="$emit('close')">
    <template #actions>
      <button v-if="event && canEdit" class="icon-button edit-event" type="button" title="Редактировать мероприятие"
        aria-label="Редактировать мероприятие" :disabled="busy" @click="$emit('edit', event)">
        <Pencil :size="18" />
      </button>
    </template>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <p v-else-if="!event" class="muted" role="status">Загружаем мероприятие…</p>
    <template v-else>
      <dl class="detail-list">
        <div><dt><CalendarDays :size="18" />Дата</dt><dd>{{ dateLong(event.date) }}</dd></div>
        <div><dt><Clock3 :size="18" />Время</dt><dd>{{ timeShort(event.start_time) }}–{{ timeShort(event.end_time) }}</dd></div>
        <div><dt><MapPin :size="18" />Место</dt><dd>{{ event.location }}</dd></div>
        <div v-if="event.responsible"><dt><UserRound :size="18" />Ответственный</dt><dd>{{ event.responsible.full_name }}</dd></div>
        <div>
          <dt><UsersRound :size="18" />Соорганизаторы</dt>
          <dd v-if="!event.coorganizers.length">Не указаны</dd>
          <dd v-else><ul><li v-for="person in event.coorganizers" :key="person.id">{{ person.full_name }}</li></ul></dd>
        </div>
      </dl>
      <section class="detail-description"><h3>Описание</h3><p>{{ event.description || 'Описание не добавлено' }}</p></section>
      <label v-if="started && canMark" class="completion-control">
        <input type="checkbox" :checked="event.is_held" :disabled="busy" @change="changeCompletion($event.target)" />
        Мероприятие проведено
        <span v-if="busy" class="field-hint" role="status">Сохраняем…</span>
      </label>
      <p v-else-if="started" class="completion-status">{{ event.is_held ? 'Мероприятие проведено' : 'Мероприятие не проведено' }}</p>
      <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>
    </template>
  </ModalDialog>
</template>
