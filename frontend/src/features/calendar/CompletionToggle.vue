<script setup>
import { computed, ref } from 'vue'
import { request } from '../../shared/api'
import { profile, canModerate } from '../auth/session'
import { timeShort } from './dates'
const props = defineProps({ event: Object, now: String, compact: Boolean })
const emit = defineEmits(['changed', 'busy'])
const busy = ref(false)
const error = ref('')
const allowed = computed(
  () =>
    canModerate(profile.value) ||
    [props.event.responsible, ...props.event.extra_leads].some((p) => p && p.id === profile.value?.id),
)
const started = computed(() => props.now >= props.event.date + 'T' + timeShort(props.event.start_time))
async function update(input) {
  busy.value = true
  error.value = ''
  emit('busy', true)
  try {
    const saved = await request('/events/' + props.event.id + '/completion', {
      method: 'PUT',
      body: { is_held: input.checked },
    })
    emit('changed', props.event.id, saved.is_held)
  } catch (e) {
    input.checked = props.event.is_held
    error.value = e.message
  } finally {
    busy.value = false
    emit('busy', false)
  }
}
</script>
<template>
  <div
    v-if="allowed || (!compact && started)"
    class="completion"
    :class="{ compact, done: event.is_held, waiting: !started }"
  >
    <label
      v-if="allowed"
      :title="started ? 'Достаточно одной отметки от любого ответственного' : 'Доступно с начала мероприятия'"
    >
      <input
        type="checkbox"
        :checked="event.is_held"
        :disabled="busy || !started"
        @change="update($event.target)"
        :aria-label="compact ? 'Проведено · ' + event.title : 'Мероприятие проведено'"
      />
      <span
        >{{ compact ? 'Проведено' : 'Мероприятие проведено' }}<small v-if="!started">С начала мероприятия</small>
        <small v-else-if="!compact">Достаточно одной отметки от любого ответственного.</small></span
      >
    </label>
    <span v-else>{{ event.is_held ? 'Мероприятие проведено' : 'Мероприятие не проведено' }}</span>
    <small role="status" v-if="busy">Сохраняем…</small>
    <small role="alert" class="form-error" v-if="error">{{ error }}</small>
  </div>
</template>
<style scoped>
.completion {
  background: var(--accent-light);
  color: var(--accent-strong);
  font-weight: 800;
  font-size: 14px;
  border-radius: 11px;
  padding: 13px;
  margin-bottom: 12px;
}
.completion label {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
}
.completion input {
  accent-color: var(--accent);
  width: 19px;
  height: 19px;
  flex: none;
  margin: 0;
}
.completion small {
  display: block;
  margin-top: 3px;
  font-weight: 600;
  line-height: 1.4;
}
.compact {
  max-width: 158px;
  font-size: 12px;
  flex: none;
  margin: 6px;
  padding: 9px 11px;
}
.waiting {
  color: var(--muted);
  background: var(--soft);
}
.waiting label {
  cursor: default;
}
.done {
  color: #126545;
  background: #e0f7ea;
}
.done input {
  accent-color: #198453;
}
@media (max-width: 720px) {
  .compact {
    grid-column: 1/-1;
    grid-row: 2;
    max-width: none;
    justify-self: start;
    margin: 0 6px 10px;
  }
  .compact small {
    display: inline;
    margin-left: 6px;
  }
}
</style>
