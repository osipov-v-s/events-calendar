<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { ChevronDown, Plus, X } from '@lucide/vue'
import { useRoute, useRouter } from 'vue-router'
import { request } from '../../shared/api'
import { profile } from '../auth/session'
import { markAssignmentsRead } from '../notifications/assignments'
import OrganizationForm from '../organization/OrganizationForm.vue'
import ReportForm from '../reports/ReportForm.vue'
import UserForm from '../users/UserForm.vue'
import CalendarHeader from './CalendarHeader.vue'
import DayCard from './DayCard.vue'
import DeleteEvent from './DeleteEvent.vue'
import EventDetails from './EventDetails.vue'
import EventForm from './EventForm.vue'
import WeekNavigator from './WeekNavigator.vue'
import { addDays, eventsCount, monday, todayIn, validDate } from './dates'

const props = defineProps({ settings: Object, nativePush: Boolean, pushActive: Boolean, pushError: String })
const emit = defineEmits(['sign-out', 'enable-push', 'organization-saved'])
const route = useRoute()
const router = useRouter()
const admin = computed(() => profile.value?.role === 'ADMIN')
const today = ref(todayIn(props.settings.timezone))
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
const notice = ref('')
let noticeTimer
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
  if (typeof value !== 'string' || !/^\d+$/.test(value) || !Number.isSafeInteger(Number(value))) return
  const id = Number(value)
  if (!id) return
  modal.value = { type: 'details', id, linked: true }
  if (mine.value) {
    void markAssignmentsRead([id]).then(() => window.dispatchEvent(new Event('calendar:assignment'))).catch(() => {})
  }
}, { immediate: true })
watch(selected, (date) => { showPast.value = date < today.value }, { immediate: true })

function refreshToday() {
  today.value = todayIn(props.settings.timezone)
}

function refreshCalendar() {
  refreshToday()
  if (!modal.value) revision.value++
}

onMounted(() => {
  tick = setInterval(refreshToday, 30000)
  window.addEventListener('focus', refreshCalendar)
  window.addEventListener('calendar:assignment', refreshCalendar)
})
onUnmounted(() => {
  clearInterval(tick)
  clearTimeout(noticeTimer)
  window.removeEventListener('focus', refreshCalendar)
  window.removeEventListener('calendar:assignment', refreshCalendar)
})

function navigate(date, filtered = mine.value, event) {
  const query = { date }
  if (filtered) query.mine = '1'
  if (event) query.event = String(event)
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

async function followAssignment(event) {
  if (!event) {
    await goToWeek(today.value, true)
    return
  }
  showPast.value = event.date < today.value
  await navigate(event.date, true, event.id)
  if (loading.value) scrollTarget = event.date
  else await scrollToDay(event.date)
}

function closeModal() {
  if (modal.value?.linked) {
    const query = { ...route.query }
    delete query.event
    void router.replace({ query })
  }
  modal.value = null
}

function announce(text) {
  closeModal()
  notice.value = text
  clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { notice.value = '' }, 5500)
}

async function eventSaved(event) {
  announce('Мероприятие создано')
  revision.value++
  await selectDay(event.date)
}

function eventDeleted() {
  announce('Мероприятие удалено')
  revision.value++
}

function organizationSaved(organization) {
  emit('organization-saved', organization)
  announce('Настройки организации сохранены')
}
</script>

<template>
  <CalendarHeader
    :profile="profile" :organization="settings.organization"
    :native-push="nativePush" :push-enabled="settings.push_enabled" :push-active="pushActive"
    @today="goToWeek(today, false)" @assignment="followAssignment"
    @add-user="modal = { type: 'user' }" @report="modal = { type: 'report' }"
    @settings="modal = { type: 'organization' }"
    @sign-out="$emit('sign-out')" @enable-push="$emit('enable-push')"
  />
  <main class="shell calendar-main">
    <div class="calendar-title">
      <h1>Календарь мероприятий</h1>
      <button v-if="admin" type="button" class="button primary create-button" @click="modal = { type: 'create', date: selected }">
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
          :admin="admin" :mine="mine"
          @add="modal = { type: 'create', date: $event }"
          @open="modal = { type: 'details', id: $event.id, title: $event.title }"
          @remove="modal = { type: 'delete', event: $event }"
        />
      </div>
    </div>
  </main>
  <EventForm v-if="modal?.type === 'create'" :date="modal.date" @close="closeModal" @saved="eventSaved" />
  <EventDetails v-else-if="modal?.type === 'details'" :key="modal.id" :event-id="modal.id" :event-title="modal.title" @close="closeModal" />
  <DeleteEvent v-else-if="modal?.type === 'delete'" :event="modal.event" @close="closeModal" @deleted="eventDeleted" />
  <UserForm v-else-if="modal?.type === 'user'" @close="closeModal" @saved="announce('Пользователь добавлен')" />
  <ReportForm v-else-if="modal?.type === 'report'" :start="start" :end="end" @close="closeModal" @saved="announce('Отчёт сформирован')" />
  <OrganizationForm v-else-if="modal?.type === 'organization'" :organization="settings.organization" @close="closeModal" @saved="organizationSaved" />
  <div v-if="notice" class="notice" role="status">
    {{ notice }} <button type="button" class="icon-button plain" aria-label="Закрыть сообщение" @click="notice = ''"><X :size="17" /></button>
  </div>
</template>
