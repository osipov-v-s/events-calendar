<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { ArrowRight, Bell, CalendarDays } from '@lucide/vue'
import { dateLong } from '../calendar/dates'
import { listAssignments, markAssignmentsRead } from './assignments'

const emit = defineEmits(['select'])
const unread = ref([])
const error = ref('')
const menu = ref()
let timer
let controller

async function refresh() {
  controller?.abort()
  controller = new AbortController()
  try {
    unread.value = await listAssignments(controller.signal)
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
    await refresh()
  } catch (failure) {
    error.value = failure.message
  }
}

onMounted(() => {
  void refresh()
  timer = setInterval(refresh, 60000)
  window.addEventListener('focus', refresh)
  window.addEventListener('calendar:assignment', refresh)
  document.addEventListener('pointerdown', closeOutside)
  document.addEventListener('keydown', closeKeyboard)
})
onUnmounted(() => {
  controller?.abort()
  clearInterval(timer)
  window.removeEventListener('focus', refresh)
  window.removeEventListener('calendar:assignment', refresh)
  document.removeEventListener('pointerdown', closeOutside)
  document.removeEventListener('keydown', closeKeyboard)
})
</script>

<template>
  <details ref="menu" class="notification-menu">
    <summary class="icon-button bell-button" :class="{ 'bell-new': unread.length }" aria-label="Уведомления">
      <Bell :size="21" />
      <span v-if="unread.length" class="badge" :aria-label="`Новых уведомлений: ${unread.length}`">{{ unread.length > 99 ? '99+' : unread.length }}</span>
    </summary>
    <section class="notification-panel" aria-label="Назначения на мероприятия">
      <h2>Уведомления</h2>
      <p v-if="error" class="form-error" role="alert">{{ error }} <button class="text-button" @click="refresh">Повторить</button></p>
      <p v-else-if="!unread.length" class="muted">Новых назначений нет</p>
      <ul v-else class="notification-list">
        <li v-for="item in unread" :key="item.id">
          <button type="button" @click="select(item)">
            <CalendarDays :size="18" />
            <span><strong>{{ item.title }}</strong><small>{{ dateLong(item.date) }}</small></span>
          </button>
        </li>
      </ul>
      <button type="button" class="notification-all" @click="select(null)">Мои мероприятия <ArrowRight :size="17" /></button>
    </section>
  </details>
</template>
