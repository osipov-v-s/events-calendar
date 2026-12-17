<script setup>
import { CalendarMinus, ChevronRight, CircleCheck, Clock3, MapPin, Plus, Trash2, UserRound } from '@lucide/vue'
import { dayAndMonth, eventsCount, timeShort, weekday } from './dates'

defineProps({ day: Object, today: Boolean, selected: Boolean, canCreate: Boolean, canDelete: Boolean, mine: Boolean })
defineEmits(['add', 'open', 'remove'])
</script>

<template>
  <article :id="`day-${day.date}`" class="day-card" :class="{ 'current-card': today, 'selected-card': selected }">
    <header class="day-header">
      <div class="day-title">
        <div><h3>{{ weekday(day.date) }}</h3><span v-if="today" class="today-tag">Сегодня</span></div>
        <p>{{ dayAndMonth(day.date) }}</p>
      </div>
      <div class="day-actions">
        <span class="event-count">{{ eventsCount(day.events.length) }}</span>
        <button
          v-if="canCreate" type="button" class="icon-button add-button"
          :aria-label="`Добавить мероприятие на ${dayAndMonth(day.date)}`" @click="$emit('add', day.date)"
        ><Plus :size="20" /></button>
      </div>
    </header>
    <ul v-if="day.events.length" class="event-list">
      <li v-for="event in day.events" :key="event.id" class="event-row">
        <button type="button" class="event-link" @click="$emit('open', event)">
          <span class="event-time"><Clock3 :size="17" /><span><strong>{{ timeShort(event.start_time) }}</strong><small>до {{ timeShort(event.end_time) }}</small></span></span>
          <span class="event-meta">
            <strong>{{ event.title }} <CircleCheck v-if="event.is_held" class="held-icon" :size="16" aria-label="Проведено" /></strong>
            <span class="event-info">
              <span><MapPin :size="15" />{{ event.location }}</span>
              <span v-if="event.responsible"><UserRound :size="15" />{{ event.responsible.full_name }}</span>
            </span>
          </span>
          <ChevronRight :size="18" class="event-chevron" />
        </button>
        <button
          v-if="canDelete" type="button" class="icon-button plain delete-button"
          :aria-label="`Удалить «${event.title}»`" @click="$emit('remove', event)"
        ><Trash2 :size="17" /></button>
      </li>
    </ul>
    <div v-else class="day-empty"><CalendarMinus :size="18" /><span>{{ mine ? 'Вас нет в мероприятиях на этот день' : 'Мероприятий нет' }}</span></div>
  </article>
</template>
