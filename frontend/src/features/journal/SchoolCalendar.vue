<script setup>
import { computed, nextTick, ref } from 'vue'
import { CalendarDays, Check, Plus, Trash2, TriangleAlert } from '@lucide/vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { api, ru } from './journal'

const props = defineProps({ board: Object })
const emit = defineEmits(['close'])
const version = ref(props.board.version)
const cover = ref({ name: '', year: '', region: '', city: '', facing: true, ...props.board.cover })
const savedCover = ref({ ...cover.value })
let nextId = 0
function period(value) {
  return {
    id: ++nextId,
    saved: value,
    draft: value ? { ...value } : { name: '', start: props.board.today, end: props.board.today },
  }
}
const rows = ref(props.board.holidays.map(period))
const busy = ref(false)
const message = ref('')
const error = ref('')
const pending = ref(null)
const feedback = ref(null)
const changed = (r) => JSON.stringify(r.saved) !== JSON.stringify(r.draft)
const dirty = computed(
  () => rows.value.some(changed) || JSON.stringify(cover.value) !== JSON.stringify(savedCover.value),
)
function add() {
  rows.value.push(period(null))
  nextTick(() => document.querySelector('.school-period:last-of-type input')?.focus())
}
function remove(row) {
  if (row.saved) save(row, true)
  else rows.value = rows.value.filter((r) => r !== row)
}
// При сохранении одной строки оставляем остальные черновики в форме.
async function save(row = null, removeRow = false, approved = []) {
  if (busy.value) return
  const periods = rows.value
    .filter((r) => !(removeRow && r === row))
    .map((r) => (!row || r === row ? r.draft : r.saved))
    .filter(Boolean)
  busy.value = true
  error.value = message.value = ''
  try {
    const result = await api('/school', {
      method: 'PUT',
      body: { ...(row ? savedCover.value : cover.value), holidays: periods, version: version.value, approved },
    })
    if (result.conflicts.length) {
      pending.value = { row, removeRow, conflicts: result.conflicts }
      return
    }
    pending.value = null
    version.value = result.version
    if (!row) savedCover.value = { ...cover.value }
    if (removeRow) rows.value = rows.value.filter((r) => r !== row)
    for (const item of rows.value) if (!row || row === item) item.saved = { ...item.draft }
    message.value = removeRow ? 'Период убран' : row ? 'Период сохранён' : 'Настройки сохранены'
    window.dispatchEvent(new Event('journal:settings'))
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
    await nextTick()
    feedback.value?.scrollIntoView({ block: 'nearest' })
  }
}
function confirm() {
  const { row, removeRow, conflicts } = pending.value
  save(
    row,
    removeRow,
    conflicts.map((c) => c.id),
  )
}
</script>
<template>
  <ModalDialog
    title="Календарь и печать"
    :dirty="dirty"
    :busy="busy"
    @close="emit('close')"
    v-slot="{ requestClose }"
  >
    <div ref="feedback">
      <p v-if="error" role="alert" class="form-error">{{ error }}</p>
      <p v-if="message" role="status" class="saved"><Check :size="18" />{{ message }}</p>
    </div>
    <section v-if="pending" class="form-stack">
      <div class="warning" role="alert">
        <TriangleAlert :size="20" /><strong>В расписании есть занятия</strong>
        <p>
          В праздничные дни занятия будут удалены из журнала. Заполненные записи останутся в архиве базы. При
          отмене праздника часть занятий в конце плана может выйти за лимит часов.
        </p>
      </div>
      <div class="conflicts">
        <article v-for="c in pending.conflicts" :key="c.id">
          <b>{{ ru(c.date) }} · {{ c.group }} · {{ c.count }} ч.</b>
          <span>{{ c.teacher }} · {{ c.program }}</span>
          <small
            >{{ c.holiday ? 'Удалить из расписания' : 'За пределами плана' }} · С записями {{ c.filled }}</small
          >
        </article>
      </div>
      <div class="modal-actions">
        <button class="button secondary" :disabled="busy" @click="pending = null">Вернуться</button>
        <button class="button danger" :disabled="busy" @click="confirm">
          {{ pending.conflicts.some((c) => c.holiday) ? 'Удалить занятия и сохранить' : 'Подтвердить изменения' }}
        </button>
      </div>
    </section>
    <form v-else class="form-stack jr-form" @submit.prevent="save()" @input="message = error = ''">
      <strong>Праздники и каникулы</strong>
      <p class="field-hint">Периоды действуют для всех классов. Сохраните один период или все изменения сразу.</p>
      <fieldset v-for="row in rows" class="school-period" :key="row.id" :disabled="busy">
        <label
          >Название<input
            required
            maxlength="160"
            placeholder="Например, весенние каникулы"
            v-model.trim="row.draft.name"
        /></label>
        <div class="dates">
          <label>Начало<input required type="date" v-model="row.draft.start" /></label>
          <label>Конец<input required type="date" :min="row.draft.start" v-model="row.draft.end" /></label>
        </div>
        <p v-if="row.draft.start && row.draft.end && row.draft.end < row.draft.start" class="form-error">
          Конец периода не может быть раньше начала.
        </p>
        <div class="period-actions">
          <button class="text-button remove" type="button" @click="remove(row)">
            <Trash2 :size="15" />Убрать
          </button>
          <button
            type="button"
            class="button secondary"
            :disabled="
              !changed(row) ||
              !row.draft.name ||
              !row.draft.start ||
              !row.draft.end ||
              row.draft.end < row.draft.start
            "
            @click="save(row)"
          >
            <Check :size="16" />{{ changed(row) ? 'Сохранить' : 'Сохранено' }}
          </button>
        </div>
      </fieldset>
      <button type="button" class="button secondary" :disabled="busy" @click="add">
        <Plus :size="17" />Добавить период
      </button>
      <strong class="cover-title"><CalendarDays :size="17" /> Титульный лист</strong>
      <label>Учреждение<input v-model="cover.name" placeholder="Название из настроек" /></label>
      <label>Населённый пункт<input v-model="cover.city" /></label>
      <label>Регион<input v-model="cover.region" /></label>
      <label
        >Учебный год<input v-model="cover.year" placeholder="Автоматически" pattern="[0-9]{4}/[0-9]{4}"
      /></label>
      <label><input v-model="cover.facing" type="checkbox" /> Книжный разворот с содержанием</label>
      <div class="modal-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="requestClose">Закрыть</button>
        <button class="button primary" :disabled="busy || !dirty">
          {{ busy ? 'Сохраняем…' : 'Сохранить всё' }}
        </button>
      </div>
    </form>
  </ModalDialog>
</template>
<style scoped>
.school-period {
  display: grid;
  gap: 12px;
  min-width: 0;
  margin: 0;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--soft);
}
.dates {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.period-actions,
.remove,
.cover-title,
.saved {
  display: flex;
  align-items: center;
  gap: 7px;
}
.period-actions {
  justify-content: space-between;
  flex-wrap: wrap;
}
.remove {
  color: #b92441;
}
.cover-title {
  margin-top: 12px;
}
.conflicts {
  max-height: 42dvh;
  overflow: auto;
}
.conflicts article {
  display: grid;
  gap: 4px;
  padding: 12px 4px;
  border-bottom: 1px solid var(--line);
  font-size: 14px;
  overflow-wrap: anywhere;
}
.conflicts small {
  color: var(--muted);
}
.warning,
.saved {
  background: #fff5e1;
  color: #854307;
  padding: 14px;
  border-radius: 12px;
  font-size: 14px;
}
.warning svg {
  vertical-align: middle;
  margin-right: 6px;
}
.warning p {
  margin-top: 8px;
}
.saved {
  background: #e4f7ec;
  color: #116a46;
  margin-bottom: 12px;
}
@media (max-width: 420px) {
  .dates {
    grid-template-columns: minmax(0, 1fr);
  }
  .school-period {
    padding: 11px;
  }
}
</style>
