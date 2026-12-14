<script setup>
import { CalendarDays, ChevronLeft, ChevronRight, SlidersHorizontal } from '@lucide/vue'
import { dateLong, dateNumber, eventsCount, weekLabel, weekdayShort } from './dates'

defineProps({
  days: Array, today: String, selected: String, start: String, end: String,
  mine: Boolean, admin: Boolean,
})
defineEmits(['move', 'today', 'select', 'filter'])
</script>

<template>
  <section class="week-panel" aria-label="Выбор недели">
    <div class="week-toolbar">
      <div class="week-heading">
        <span class="week-icon"><CalendarDays :size="22" /></span>
        <h2>{{ weekLabel(start, end) }}</h2>
      </div>
      <div class="week-actions">
        <button type="button" class="button secondary today-button" @click="$emit('today')">Сегодня</button>
        <div class="week-arrows">
          <button type="button" class="icon-button" aria-label="Предыдущая неделя" @click="$emit('move', -1)"><ChevronLeft :size="20" /></button>
          <button type="button" class="icon-button" aria-label="Следующая неделя" @click="$emit('move', 1)"><ChevronRight :size="20" /></button>
        </div>
      </div>
    </div>
    <div class="week-grid" aria-label="Дни недели">
      <button
        v-for="day in days" :key="day.date" type="button" class="week-day"
        :class="{ 'day-selected': day.date === selected, 'day-today': day.date === today }"
        :aria-current="day.date === today ? 'date' : undefined"
        :aria-pressed="day.date === selected"
        :aria-label="`${dateLong(day.date)}, ${eventsCount(day.events.length)}`"
        @click="$emit('select', day.date)"
      >
        <span>{{ weekdayShort(day.date) }}</span>
        <strong>{{ dateNumber(day.date) }}</strong>
        <span class="week-dot" :class="{ 'has-events': day.events.length }"></span>
      </button>
    </div>
  </section>
  <div v-if="!admin" class="agenda-filter">
    <SlidersHorizontal :size="17" aria-hidden="true" />
    <div class="segmented" role="group" aria-label="Фильтр мероприятий">
      <button type="button" :aria-pressed="!mine" @click="$emit('filter', false)">Все</button>
      <button type="button" :aria-pressed="mine" @click="$emit('filter', true)">Со мной</button>
    </div>
  </div>
</template>
