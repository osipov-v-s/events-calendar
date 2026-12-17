<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { CalendarDays, Clock3, MapPin, UserRound, UsersRound } from '@lucide/vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { request } from '../../shared/api'
import { dateLong, timeShort } from './dates'

const props = defineProps({ eventId: Number, eventTitle: String })
defineEmits(['close'])
const event = ref(null)
const error = ref('')
const controller = new AbortController()

onMounted(async () => {
  try {
    event.value = await request(`/events/${props.eventId}`, { signal: controller.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = failure.message
  }
})
onUnmounted(() => controller.abort())
</script>

<template>
  <ModalDialog :title="event?.title || eventTitle || 'Мероприятие'" @close="$emit('close')">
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
    </template>
  </ModalDialog>
</template>
