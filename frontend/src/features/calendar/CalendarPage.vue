<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { ChevronDown, Plus } from '@lucide/vue'
import { useRoute, useRouter } from 'vue-router'
import { request } from '../../shared/api'
import { canModerate, profile } from '../auth/session'
import { markAssignmentsRead } from '../notifications/assignments'
import DayCard from './DayCard.vue'
import DeleteEvent from './DeleteEvent.vue'
import EventDetails from './EventDetails.vue'
import EventForm from './EventForm.vue'
import WeekNavigator from './WeekNavigator.vue'
import { addDays, calendarTimeIn, eventsCount, monday, validDate } from './dates'

const props = defineProps({ settings: Object, pushError: String })
const emit = defineEmits(['notice'])
const route = useRoute()
const router = useRouter()
const admin = computed(() => profile.value?.role === 'ADMIN')
const canManageEvents = computed(() => canModerate(profile.value))
const now = ref(calendarTimeIn(props.settings.timezone))
const today = computed(() => now.value.slice(0, 10))
const minEventDate = computed(() => props.settings.organization.block_past_creation ? today.value : undefined)
const selected = computed(() => validDate(route.query.date) ? route.query.date : today.value)
const start = computed(() => monday(selected.value))
const end = computed(() => addDays(start.value, 6))
const mine = computed(() => !admin.value && route.query.mine === '1')
const showPast = ref(false)
const events = ref([])
const loading = ref(true)
const error = ref('')
const revision = ref(0)
const modal = ref(null)
let tick
let scrollTarget

const days = computed(() => {
  const byDay = new Map()
  for (const event of events.value) {
    if (!byDay.has(event.date)) byDay.set(event.date, [])
    byDay.get(event.date).push(event)
  }
  return Array.from({ length: 7 }, (_, index) => {
    const date = addDays(start.value, index)
    return { date, events: byDay.get(date) || [] }
  })
})
const pastCount = computed(() => days.value.filter((day) => day.date < today.value).length)
const currentWeek = computed(() => start.value <= today.value && today.value <= end.value)
const visibleDays = computed(() => currentWeek.value && !showPast.value
  ? days.value.filter((day) => day.date >= today.value)
  : days.value,
)

function canCreateOn(date) {
  return canManageEvents.value && (!minEventDate.value || date >= minEventDate.value)
}

function canDeleteOn(date) {
  return canManageEvents.value && (!props.settings.organization.block_past_deletion || date >= today.value)
}

async function scrollToDay(date) {
  await nextTick()
  const behavior = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
  document.getElementById(`day-${date}`)?.scrollIntoView({ behavior, block: 'start' })
}

watch([start, end, mine, revision], async ([from, to, filtered], _previous, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  loading.value = true
  error.value = ''
  events.value = []
  try {
    const query = new URLSearchParams({ start: from, end: to, mine: String(filtered) })
    events.value = await request(`/events?${query}`, { signal: controller.signal })
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = failure.message
  } finally {
    if (!controller.signal.aborted) {
      loading.value = false
      if (scrollTarget) {
        void scrollToDay(scrollTarget)
        scrollTarget = undefined
      }
    }
  }
}, { immediate: true })

watch(() => route.query.event, (value) => {
  if (!value && modal.value?.linked && modal.value.type === 'details') modal.value = null
  if (typeof value !== 'string' || !/^\d+$/.test(value) || !Number.isSafeInteger(Number(value))) return
  const id = Number(value)
  if (!id) return
  modal.value = { type: 'details', id, linked: true }
  if (mine.value) {
    void markAssignmentsRead([id]).then(() => window.dispatchEvent(new Event('calendar:assignment'))).catch(() => {})
  }
}, { immediate: true })
watch(selected, (date) => { showPast.value = date < today.value }, { immediate: true })

function refreshTime() {
  now.value = calendarTimeIn(props.settings.timezone)
}

function refreshCalendar() {
  refreshTime()
  if (!modal.value) revision.value++
}

onMounted(() => {
  tick = setInterval(refreshTime, 15000)
  window.addEventListener('focus', refreshCalendar)
  window.addEventListener('calendar:assignment', refreshCalendar)
})
onUnmounted(() => {
  clearInterval(tick)
  window.removeEventListener('focus', refreshCalendar)
  window.removeEventListener('calendar:assignment', refreshCalendar)
})

function navigate(date, filtered = mine.value) {
  const query = { date }
  if (filtered) query.mine = '1'
  return router.push({ name: route.name, query })
}

async function selectDay(date) {
  if (date < today.value) showPast.value = true
  await navigate(date)
  if (loading.value) scrollTarget = date
  else await scrollToDay(date)
}

function moveWeek(direction) {
  const next = addDays(start.value, direction * 7)
  if (validDate(next)) goToWeek(next === monday(today.value) ? today.value : next)
}

async function goToWeek(date, filtered = mine.value) {
  scrollTarget = undefined
  showPast.value = date < today.value
  await navigate(date, filtered)
  window.scrollTo({ top: 0 })
}

function closeModal() {
  if (modal.value?.type === 'edit') {
    modal.value = { type: 'details', id: modal.value.event.id, linked: modal.value.linked }
    return
  }
  if (modal.value?.linked) {
    const query = { ...route.query }
    delete query.event
    void router.replace({ query })
    if (loading.value) scrollTarget = selected.value
    else void scrollToDay(selected.value)
  }
  modal.value = null
}

async function eventSaved(event) {
  emit('notice', modal.value.type === 'edit' ? 'Изменения сохранены' : 'Мероприятие создано')
  modal.value = null
  window.dispatchEvent(new Event('calendar:assignment'))
  await selectDay(event.date)
}

function eventDeleted() {
  closeModal()
  emit('notice', 'Мероприятие удалено')
  // Модератор может удалить событие, которое есть и в его уведомлениях.
  window.dispatchEvent(new Event('calendar:assignment'))
}

function updateCompletion(id, isHeld) {
  const event = events.value.find((item) => item.id === id)
  if (event) event.is_held = isHeld
}
</script>

<template>
  <main class="shell calendar-main">
    <div class="calendar-title">
      <h1>Календарь мероприятий</h1>
      <button v-if="canCreateOn(selected)" type="button" class="button primary create-button" @click="modal = { type: 'create', date: selected }">
        <Plus :size="20" /> Новое мероприятие
      </button>
    </div>
    <p v-if="pushError" class="form-error" role="status">{{ pushError }}</p>
    <WeekNavigator
      :days="days" :today="today" :selected="selected" :start="start" :end="end" :mine="mine" :admin="admin"
      @move="moveWeek" @today="goToWeek(today)" @select="selectDay" @filter="navigate(selected, $event)"
    />
    <div v-if="error" class="state-message error-state" role="alert">
      <p>{{ error }}</p><button class="button secondary" @click="revision++">Повторить</button>
    </div>
    <div v-else class="agenda" :aria-busy="loading">
      <div class="agenda-heading">
        <h2>Мероприятия недели</h2>
        <span v-if="!loading">{{ eventsCount(events.length) }}</span>
      </div>
      <button
        v-if="currentWeek && pastCount" type="button" class="past-button" :aria-expanded="showPast"
        @click="showPast = !showPast"
      ><ChevronDown :size="18" /> {{ showPast ? 'Свернуть прошедшие дни' : 'Показать прошедшие дни' }}</button>
      <div v-if="loading" class="state-message" role="status">Загружаем мероприятия…</div>
      <div v-else class="day-list">
        <DayCard
          v-for="day in visibleDays" :key="day.date" :day="day" :today="day.date === today" :selected="day.date === selected"
          :can-create="canCreateOn(day.date)" :can-delete="canDeleteOn(day.date)" :mine="mine"
          @add="modal = { type: 'create', date: $event }"
          @open="modal = { type: 'details', id: $event.id, title: $event.title }"
          @remove="modal = { type: 'delete', event: $event }"
        />
      </div>
    </div>
  </main>
  <EventForm
    v-if="modal?.type === 'create' || modal?.type === 'edit'"
    :event="modal.event" :date="modal.event?.date || modal.date" :min-date="minEventDate" :now="now"
    :date-locked="modal.type === 'edit' && !canDeleteOn(modal.event.date)"
    @close="closeModal" @saved="eventSaved"
  />
  <EventDetails
    v-else-if="modal?.type === 'details'" :key="modal.id" :event-id="modal.id" :event-title="modal.title" :now="now"
    @close="closeModal" @edit="modal = { type: 'edit', event: $event, linked: modal.linked }" @completion="updateCompletion"
  />
  <DeleteEvent v-else-if="modal?.type === 'delete'" :event="modal.event" @close="closeModal" @deleted="eventDeleted" />
</template>
