<script setup>
import { computed, ref } from 'vue'
import StudentForm from './StudentForm.vue'
import { ChevronRight, CircleCheck, UserPlus, Square } from '@lucide/vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { api, ru } from './journal'
const props = defineProps({ program: Object, today: String, tab: String, editable: Boolean })
const emit = defineEmits(['saved'])
const schedule = computed(() => props.program.selected)
const from = ref(schedule.value.start)
const until = ref(schedule.value.end)
const gaps = ref(false)
const form = ref(null)
const busy = ref(false)
const error = ref('')
const success = ref('')
const rows = computed(() =>
  schedule.value.lessons.filter(
    (l) =>
      l.date >= from.value && l.date <= until.value && (!gaps.value || (!l.complete && l.date <= props.today)),
  ),
)
const due = computed(() => rows.value.filter((l) => l.date <= props.today))
const missing = computed(() => due.value.reduce((n, l) => n + l.missing, 0))
function cycle(mark) {
  return !mark ? 'Н' : mark === 'Н' ? '+' : ''
}
function setMark(row, id, value) {
  if (value) row.marks[id] = value
  else delete row.marks[id]
}
function status(student, row) {
  if (student.joined && student.joined > row.date) return 'Не зачислен'
  if (student.withdrawn && row.date >= student.withdrawn) return 'Выбыл'
  return ''
}
function canMark(student, row) {
  return props.editable && !status(student, row)
}
const studentForm = ref(null)
function rosterSaved(message) {
  studentForm.value = null
  success.value = message
  emit('saved')
}
function fill(row) {
  for (const s of schedule.value.students) if (canMark(s, row) && !row.marks[s.id]) row.marks[s.id] = '+'
}
function versions() {
  return {
    version: schedule.value.version,
    group_version: schedule.value.group_version,
    program_version: props.program.version,
  }
}
function closeForm() {
  form.value = null
  error.value = ''
}
function open(row) {
  error.value = ''
  success.value = ''
  const entry = { ...row, marks: { ...row.marks } }
  entry.topic ||= row.plan
  form.value = { entry, initial: JSON.stringify(entry), versions: versions(), students: schedule.value.students }
}
function changeCell(row, id, value) {
  const entry = { ...row, marks: { ...row.marks } }
  setMark(entry, id, value)
  save([entry])
}
function keyboard(event, row, id) {
  const key = event.key.toLowerCase()
  const button = event.target
  if (key.startsWith('arrow')) {
    event.preventDefault()
    const cell = button.parentElement
    const i = cell.parentElement.rowIndex + ({ arrowup: -1, arrowdown: 1 }[key] || 0)
    const j = cell.cellIndex + ({ arrowleft: -1, arrowright: 1 }[key] || 0)
    cell.closest('table').rows[i]?.cells[j]?.querySelector('button')?.focus()
  }
  const value = { н: 'Н', y: 'Н', '+': '+', delete: '', backspace: '' }[key]
  if (value !== undefined && row.date <= props.today && !busy.value) changeCell(row, id, value)
}
async function save(entries) {
  if (busy.value) return
  error.value = ''
  success.value = ''
  busy.value = true
  try {
    const result = await api('/programs/' + props.program.id + '/schedules/' + schedule.value.id + '/entries', {
      method: 'PUT',
      body: {
        ...(form.value?.versions || versions()),
        lessons: entries.map(({ key, topic, note, marks }) => ({ key, topic, note, marks })),
      },
    })
    // До следующего обновления можно сразу проставлять соседние отметки.
    if (schedule.value.version <= result.version) {
      schedule.value.version = result.version
      for (const entry of entries) {
        const row = schedule.value.lessons.find((l) => l.key === entry.key)
        if (row) Object.assign(row, { marks: entry.marks, topic: entry.topic, note: entry.note })
      }
    }
    form.value = null
    success.value = 'Сохранено'
    emit('saved')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
function bulk() {
  const entries = JSON.parse(JSON.stringify(due.value))
  for (const row of entries) fill(row)
  save(entries)
}
</script>
<template>
  <div class="jr-line jr-dates">
    <label>С <input v-model="from" type="date" :min="schedule.start" :max="schedule.end" /></label>
    <label>По <input v-model="until" type="date" :min="from" :max="schedule.end" /></label>
    <label><input type="checkbox" v-model="gaps" /> Только незаполненные</label>
  </div>
  <p class="jr-muted">
    Заполнено {{ due.filter((l) => l.complete).length }} из {{ due.length }} · Без темы
    {{ due.filter((l) => !l.topic).length }} · Не хватает отметок {{ missing }}
  </p>
  <p v-if="error && !form" class="form-error" role="alert">{{ error }}</p>
  <span class="jr-ok" role="status" v-if="success">{{ success }}</span>
  <p v-if="!rows.length" class="jr-empty">Нет занятий по выбранным условиям</p>
  <template v-else-if="tab === 'lessons'">
    <button
      class="jr-lesson"
      v-for="l in rows"
      :key="l.key"
      :disabled="!editable || l.date > today"
      @click="open(l)"
    >
      <span class="jr-day"
        >{{ ru(l.date) }}<small>Занятие № {{ l.number }}</small></span
      >
      <span
        ><strong>{{ l.topic || l.plan || 'Тема не задана' }}</strong>
        <small v-if="!l.topic && l.plan">По плану</small><small v-if="l.note">{{ l.note }}</small></span
      >
      <span v-if="l.date > today" class="jr-muted">Предстоит</span>
      <span v-else-if="l.complete" class="jr-ok"><CircleCheck :size="16" /> Заполнено</span>
      <span v-else class="jr-warning">{{
        [!l.topic ? 'Нет темы' : '', l.missing ? 'Нет отметок — ' + l.missing : ''].filter(Boolean).join(' · ')
      }}</span>
      <ChevronRight :size="17" />
    </button>
  </template>
  <template v-else>
    <div class="jr-line">
      <p class="jr-muted">+ присутствует · Н отсутствует · пустая клетка без отметки</p>
      <button v-if="editable" type="button" class="button secondary" :disabled="busy" @click="studentForm = {}">
        <UserPlus :size="17" />Добавить ученика
      </button>
      <button
        class="button jr-fill"
        v-if="editable"
        :disabled="busy || !missing || due.length > 250"
        @click="form = { bulk: true, versions: versions() }"
      >
        Заполнить пустые +
      </button>
    </div>
    <div class="jr-table">
      <table>
        <thead>
          <tr>
            <th>Ученик</th>
            <th v-for="l in rows" :key="l.key">
              <button :disabled="!editable || l.date > today" @click="open(l)" :title="l.topic || l.plan">
                {{ ru(l.date).slice(0, 5) }}<br />№ {{ l.number }}
              </button>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in schedule.students" :key="s.id">
            <th>
              {{ s.name }}
              <small v-if="s.joined" class="jr-enrolment">С {{ ru(s.joined) }}</small>
              <small v-if="s.withdrawn" class="jr-enrolment"
                >{{ s.withdrawn <= today ? 'Выбыл' : 'Выбывает' }} с {{ ru(s.withdrawn) }}</small
              >
              <button
                v-if="editable"
                class="text-button"
                :disabled="busy"
                @click="studentForm = { student: s }"
                :aria-label="(s.withdrawn ? 'Изменить дату выбытия · ' : 'Убрать · ') + s.name"
              >
                {{ s.withdrawn ? 'Изменить дату' : 'Убрать' }}
              </button>
            </th>
            <td v-for="l in rows" :key="l.key">
              <small class="jr-inactive" v-if="status(s, l)">{{ status(s, l) }}</small>
              <button
                v-else
                :aria-busy="busy"
                :class="{ 'jr-warning': l.marks[s.id] === 'Н' }"
                :disabled="!canMark(s, l) || l.date > today"
                :aria-label="s.name + ' ' + l.key + ' ' + (l.marks[s.id] || 'пусто')"
                @keydown="keyboard($event, l, s.id)"
                @click="changeCell(l, s.id, cycle(l.marks[s.id]))"
              >
                <template v-if="l.marks[s.id]">{{ l.marks[s.id] }}</template
                ><Square v-else-if="editable && l.date <= today" :size="15" class="jr-empty-box" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </template>
  <details v-if="schedule.outside.length" class="jr-review">
    <summary>Записи вне расписания · {{ schedule.outside.length }}</summary>
    <p class="jr-muted">Сохранены при переносе. В сводке не учитываются.</p>
    <div v-for="row in schedule.outside" :key="row.key">
      <b>{{ ru(row.key.slice(0, 10)) }} {{ row.topic }} {{ row.note }}</b>
      <div v-for="s in schedule.students" :key="s.id">{{ s.name }} · {{ row.marks?.[s.id] }}</div>
    </div>
  </details>
  <StudentForm
    v-if="studentForm"
    :schedule="schedule"
    :student="studentForm.student"
    :today="today"
    @close="studentForm = null"
    @saved="rosterSaved"
  />
  <ModalDialog
    v-if="form"
    v-slot="{ requestClose }"
    :title="form.bulk ? 'Заполнить посещаемость?' : ru(form.entry.date) + ' · № ' + form.entry.number"
    :dirty="!!form.entry && JSON.stringify(form.entry) !== form.initial"
    :busy="busy"
    @close="closeForm"
  >
    <form class="form-stack jr-form" @submit.prevent="form.bulk ? bulk() : save([form.entry])">
      <p v-if="form.bulk">
        Поставить «+» в пустых ячейках за выбранный период по сегодняшний день? Уже внесённые отметки сохранятся.
      </p>
      <template v-else>
        <label
          >Фактическая тема<input
            v-model.trim="form.entry.topic"
            maxlength="500"
            placeholder="Введите тему занятия"
        /></label>
        <p v-if="!form.entry.complete" class="jr-muted">
          Проверьте тему перед сохранением. Для черновика можно оставить поле пустым.
        </p>
        <label>Заметка<textarea v-model.trim="form.entry.note" maxlength="500" rows="2"></textarea></label>
        <div class="jr-line">
          <strong>Посещаемость</strong
          ><button type="button" class="button jr-fill" @click="fill(form.entry)">Заполнить пустые +</button>
        </div>
        <p class="jr-muted">+ присутствует · Н отсутствует</p>
        <div class="jr-register">
          <div class="jr-student" v-for="s in form.students" :key="s.id">
            <span>{{ s.name }}</span>
            <div class="segmented" v-if="canMark(s, form.entry)">
              <button
                type="button"
                v-for="v in ['+', 'Н', '']"
                :key="v"
                :aria-pressed="(form.entry.marks[s.id] || '') === v"
                @click="setMark(form.entry, s.id, v)"
              >
                <template v-if="v">{{ v }}</template
                ><Square v-else aria-label="Без отметки" :size="15" />
              </button>
            </div>
            <small v-else>{{ status(s, form.entry) }}</small>
          </div>
        </div>
      </template>
      <p class="form-error" v-if="error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" @click="requestClose">Отмена</button>
        <button class="button primary" :disabled="busy">{{ busy ? 'Сохранение…' : 'Сохранить' }}</button>
      </div>
    </form>
  </ModalDialog>
</template>
