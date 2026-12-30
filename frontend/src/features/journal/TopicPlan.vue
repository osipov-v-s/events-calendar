<script setup>
import { computed, ref } from 'vue'
import { Pencil, Plus, Trash2 } from '@lucide/vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { api } from './journal'
const props = defineProps({ program: Object, editable: Boolean })
const emit = defineEmits(['saved'])
const source = computed(() => (props.program.selected?.topics != null ? props.program.selected : props.program))
const topics = computed(() => source.value.topics)
const total = computed(() => topics.value.reduce((sum, t) => sum + t.hours, 0))
const form = ref(null)
const busy = ref(false)
const error = ref('')
const note = ref('')
function open(index, remove = false) {
  const { id, version, topics } = source.value
  const original = topics[index] || { name: '', hours: 1 }
  // Периодический запрос журнала не должен менять редактируемую строку.
  form.value = {
    version,
    index,
    topics,
    original,
    ...original,
    remove,
    scheduleId: source.value === props.program ? null : id,
  }
  note.value = error.value = ''
}
async function save() {
  const { version, index, topics, name, hours, remove, scheduleId } = form.value
  const next = topics.slice()
  if (remove) next.splice(index, 1)
  else next[index] = { name, hours }
  busy.value = true
  try {
    const query = scheduleId ? '?schedule_id=' + scheduleId : ''
    await api('/programs/' + props.program.id + '/topics' + query, {
      method: 'PUT',
      body: { version, topics: next },
    })
    note.value = remove ? 'Тема удалена' : 'Тема сохранена'
    form.value = null
    emit('saved')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="jr-line plan-overview">
    <span
      >В плане <b>{{ total }} из {{ program.hours }} ч.</b></span
    >
    <button v-if="editable" class="text-button" @click="open(topics.length)">
      <Plus :size="16" /> Добавить тему
    </button>
  </div>
  <p v-if="total !== program.hours" class="form-note">
    Для печати распределите ещё {{ program.hours - total }} ч. по темам.
  </p>
  <p class="jr-muted" v-if="!topics.length">Добавьте темы вручную или загрузите из Excel.</p>
  <p class="jr-ok" role="status" v-if="note">{{ note }}</p>
  <div class="jr-topic" v-for="(topic, i) in topics" :key="i">
    <small>{{ i + 1 }}</small
    ><span>{{ topic.name }}</span
    ><b>{{ topic.hours }} ч.</b>
    <div v-if="editable" class="topic-actions">
      <button
        class="icon-button plain"
        :aria-label="'Изменить тему ' + (i + 1)"
        title="Изменить тему и часы"
        @click="open(i)"
      >
        <Pencil :size="16" />
      </button>
      <button
        class="icon-button plain delete-button"
        :aria-label="'Удалить тему ' + (i + 1)"
        title="Удалить тему"
        @click="open(i, true)"
      >
        <Trash2 :size="16" />
      </button>
    </div>
  </div>
  <ModalDialog
    v-if="form"
    v-slot="{ requestClose }"
    :busy="busy"
    :dirty="form.name !== form.original.name || form.hours !== form.original.hours"
    :title="form.remove ? 'Удалить тему?' : form.index === form.topics.length ? 'Добавить тему' : 'Изменить тему'"
    @close="form = null"
  >
    <form class="form-stack jr-form" @submit.prevent="save">
      <b v-if="form.remove">{{ form.name }} · {{ form.hours }} ч.</b>
      <template v-else>
        <label>Тема занятия<textarea v-model.trim="form.name" required maxlength="500" rows="3" /></label>
        <label
          >Количество часов<input type="number" v-model.number="form.hours" required min="1" :max="program.hours"
        /></label>
      </template>
      <p class="form-note">
        {{
          form.scheduleId
            ? 'Изменится индивидуальный план этого класса.'
            : 'Изменится план всех классов, которые используют общий план программы.'
        }}
        Заполненные темы занятий сохранятся.
      </p>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" @click="requestClose">Отмена</button
        ><button class="button" :class="form.remove ? 'danger' : 'primary'" :disabled="busy">
          {{ form.remove ? 'Удалить' : 'Сохранить' }}
        </button>
      </div>
    </form>
  </ModalDialog>
</template>
<style scoped>
.plan-overview {
  padding: 16px 0;
  font-size: 14px;
  color: var(--muted);
}
.plan-overview button,
.topic-actions {
  display: flex;
  gap: 6px;
  align-items: center;
}
.jr-topic {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto;
  gap: 12px;
  align-items: center;
  overflow-wrap: anywhere;
}
.jr-topic small {
  color: var(--muted);
}
.jr-topic b {
  white-space: nowrap;
  color: var(--accent-strong);
  background: var(--accent-light);
  border-radius: 8px;
  padding: 5px 9px;
}
@media (max-width: 540px) {
  .jr-topic {
    grid-template-columns: auto 1fr auto;
    gap: 6px;
  }
  .jr-topic span {
    grid-column: 2/-1;
  }
  .jr-topic b {
    grid-column: 2;
    justify-self: start;
  }
}
</style>
