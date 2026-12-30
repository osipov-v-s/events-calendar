<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ArrowRight, Bell, BookOpen, CalendarDays } from '@lucide/vue'
import { request } from '../../shared/api'
import { dateLong } from '../calendar/dates'
import { listAssignments, markAssignmentsRead } from './assignments'

const emit = defineEmits(['select'])
const unread = ref([])
const reviews = ref([])
const count = computed(() => unread.value.length + reviews.value.length)
let lastEvents = 0
const error = ref('')
const menu = ref()
let timer
let controller

async function refresh(event) {
  if (document.hidden) return
  controller?.abort()
  controller = new AbortController()
  try {
    const { signal } = controller
    if (event || Date.now() - lastEvents >= 60000) {
      unread.value = await listAssignments(signal)
      lastEvents = Date.now()
    }
    reviews.value = await request('/journal/notifications', { signal }).catch((err) => {
      if (err.status === 404) return []
      throw err
    })
    error.value = ''
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = failure.message
  }
}

function closeOutside(event) {
  if (menu.value?.open && !menu.value.contains(event.target)) menu.value.open = false
}

function closeKeyboard(event) {
  if (event.key === 'Escape' && menu.value?.open) {
    menu.value.open = false
    menu.value.querySelector('summary').focus()
  }
}

async function select(event) {
  menu.value.open = false
  emit('select', event)
  // Отдельное назначение отмечается при открытии карточки, в том числе по ссылке из push.
  if (event || !unread.value.length) return
  try {
    await markAssignmentsRead(unread.value.map((item) => item.id))
    lastEvents = 0
    await refresh()
  } catch (failure) {
    error.value = failure.message
  }
}

onMounted(() => {
  void refresh()
  timer = setInterval(refresh, 5000)
  window.addEventListener('journal:read', refresh)
  window.addEventListener('focus', refresh)
  window.addEventListener('calendar:assignment', refresh)
  document.addEventListener('pointerdown', closeOutside)
  document.addEventListener('keydown', closeKeyboard)
})
onUnmounted(() => {
  controller?.abort()
  clearInterval(timer)
  window.removeEventListener('journal:read', refresh)
  window.removeEventListener('focus', refresh)
  window.removeEventListener('calendar:assignment', refresh)
  document.removeEventListener('pointerdown', closeOutside)
  document.removeEventListener('keydown', closeKeyboard)
})
</script>

<template>
  <details ref="menu" class="notification-menu">
    <summary class="icon-button bell-button" :class="{ 'bell-new': count }" aria-label="Уведомления">
      <Bell :size="21" />
      <span v-if="count" class="badge" :aria-label="`Новых уведомлений: ${count}`">{{
        count > 99 ? '99+' : count
      }}</span>
    </summary>
    <section class="notification-panel" aria-label="Уведомления">
      <h2>Уведомления</h2>
      <p v-if="error" class="form-error" role="alert">
        {{ error }} <button class="text-button" @click="refresh">Повторить</button>
      </p>
      <p v-else-if="!count" class="muted">Новых уведомлений нет</p>
      <ul v-else class="notification-list">
        <li v-for="review in reviews" :key="'r' + review.id">
          <RouterLink
            :to="{
              path: '/journal/' + review.program_id,
              query: { tab: 'control', group: review.schedule_id || undefined },
            }"
            @click="menu.open = false"
          >
            <BookOpen :size="18" />
            <span
              ><strong>Замечание · {{ review.title }}</strong
              ><small>{{ review.author }} · {{ review.text }}</small></span
            >
          </RouterLink>
        </li>
        <li v-for="item in unread" :key="item.id + String(item.daily)">
          <button type="button" @click="select(item)">
            <CalendarDays :size="18" />
            <span
              ><strong>{{ item.daily ? 'Сегодня · ' : '' }}{{ item.title }}</strong
              ><small>{{ dateLong(item.date) }}</small></span
            >
          </button>
        </li>
      </ul>
      <button type="button" class="notification-all" @click="select(null)">
        Мои мероприятия <ArrowRight :size="17" />
      </button>
    </section>
  </details>
</template>
