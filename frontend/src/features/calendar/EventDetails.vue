<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { CalendarDays, Clock3, MapPin, Pencil, UserRound, UsersRound } from '@lucide/vue'
import { saveFile } from '../reports/download'
import CompletionToggle from './CompletionToggle.vue'
import EventParticipation from './EventParticipation.vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { request } from '../../shared/api'
import { canModerate, profile } from '../auth/session'
import { dateLong, timeShort } from './dates'

const props = defineProps({ palette: Boolean, eventId: Number, eventTitle: String, now: String })
const emit = defineEmits(['close', 'edit', 'completion', 'replied'])
const event = ref(null)
const error = ref('')
const dirty = ref(false)
async function download(file) {
  try {
    await saveFile(await request('/calendar/files/' + file.id, { blob: true }), file.name, 'Вложение мероприятия')
  } catch (e) {
    saveError.value = e.message
  }
}
const busy = ref(false)
const saveError = ref('')
const canEdit = computed(() => canModerate(profile.value))
const leads = computed(() => [event.value.responsible, ...event.value.extra_leads].filter(Boolean))
const started = computed(
  () => event.value && props.now >= `${event.value.date}T${timeShort(event.value.start_time)}`,
)
const controller = new AbortController()

onMounted(async () => {
  try {
    event.value = await request(`/events/${props.eventId}`, { signal: controller.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = failure.message
  }
})
onUnmounted(() => controller.abort())

function completed(id, isHeld) {
  event.value.is_held = isHeld
  emit('completion', id, isHeld)
}
</script>

<template>
  <ModalDialog
    :dirty="dirty"
    :title="event?.title || eventTitle || 'Мероприятие'"
    :busy="busy"
    @close="$emit('close')"
  >
    <template #actions>
      <button
        v-if="event && canEdit && !event.birthday_for"
        class="icon-button staff-action"
        type="button"
        title="Редактировать мероприятие"
        aria-label="Редактировать мероприятие"
        :disabled="busy || dirty"
        @click="$emit('edit', event)"
      >
        <Pencil :size="18" />
      </button>
    </template>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <p v-else-if="!event" class="muted" role="status">Загружаем мероприятие…</p>
    <template v-else>
      <CompletionToggle :event="event" :now="now" @changed="completed" @busy="busy = $event" />
      <dl class="detail-list">
        <div>
          <dt><CalendarDays :size="18" />Дата</dt>
          <dd>{{ dateLong(event.date) }}</dd>
        </div>
        <div>
          <dt><Clock3 :size="18" />Время</dt>
          <dd>{{ timeShort(event.start_time) }}–{{ timeShort(event.end_time) }}</dd>
        </div>
        <div>
          <dt><MapPin :size="18" />Место</dt>
          <dd>{{ event.location }}</dd>
        </div>
        <div v-if="palette && event.kind">
          <dt>Тип</dt>
          <dd class="event-kind" :style="{ '--kind-color': event.kind.color }">{{ event.kind.name }}</dd>
        </div>
        <div v-if="leads.length">
          <dt><UserRound :size="18" />Ответственные</dt>
          <dd>
            <ul>
              <li v-for="person in leads" :key="person.id">{{ person.full_name }}</li>
            </ul>
          </dd>
        </div>
        <div v-if="event.files.length">
          <dt>Вложения</dt>
          <dd>
            <button
              v-for="file in event.files"
              :key="file.id"
              class="text-button"
              style="overflow-wrap: anywhere; max-width: 100%"
              @click="download(file)"
            >
              Скачать {{ file.name }} · {{ Math.ceil(file.size / 1024) }} КБ
            </button>
          </dd>
        </div>
        <div>
          <dt><UsersRound :size="18" />Соорганизаторы</dt>
          <dd v-if="!event.coorganizers.length">Не указаны</dd>
          <dd v-else>
            <ul>
              <li v-for="person in event.coorganizers" :key="person.id">{{ person.full_name }}</li>
            </ul>
          </dd>
        </div>
      </dl>
      <section class="detail-description">
        <h3>Описание</h3>
        <p>{{ event.description || 'Описание не добавлено' }}</p>
      </section>
      <EventParticipation
        :event="event"
        :started="started"
        @dirty="dirty = $event"
        @replied="emit('replied', event.id, $event)"
      />
      <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>
    </template>
  </ModalDialog>
</template>
