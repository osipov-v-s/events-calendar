<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  ClipboardCheck,
  ArrowLeft,
  BookOpen,
  Trash2,
  ChevronRight,
  MessageSquarePlus,
  Pencil,
  Plus,
  Printer,
  Search,
  Users,
} from '@lucide/vue'
import { canModerate, profile } from '../auth/session'
import { api, issue, ru, week } from './journal'
import ControlTable from './ControlTable.vue'
import JournalForm from './JournalForm.vue'
import TopicPlan from './TopicPlan.vue'
import Lessons from './Lessons.vue'
import './journal.css'

import { todayIn } from '../calendar/dates'
const props = defineProps({ settings: Object, pushError: String })
const emit = defineEmits(['notice'])
const router = useRouter()
const route = useRoute()
const manager = computed(() => canModerate(profile.value))
const id = route.params.id
const board = ref(null)
const program = ref(null)
const schedule = computed(() => program.value?.selected)
const search = ref('')
const pending = ref(false)
const modal = ref(null)
const error = ref('')
const updated = ref('')
const tab = computed(() => route.query.tab || (schedule.value ? 'lessons' : 'plan'))
const control = computed(() => !id && manager.value && tab.value === 'control')
const canEdit = (p) => profile.value.role === 'ADMIN' || p?.teacher_id === profile.value.id
const editable = computed(() => canEdit(program.value))
const reviews = computed(() =>
  program.value.reviews.filter((r) => !schedule.value || !r.schedule_id || r.schedule_id === schedule.value.id),
)
const visible = computed(() => board.value.programs.filter((p) => control.value || canEdit(p)))
async function editProgram(p) {
  try {
    modal.value = { kind: 'program', edit: true, program: await api('/programs/' + p.id) }
  } catch (e) {
    error.value = e.message
  }
}
async function remove(p) {
  if (!window.confirm('Убрать программу «' + p.name + '» из журнала? Записи будут сохранены в архиве.')) return
  try {
    await api('/programs/' + p.id, { method: 'DELETE' })
    window.dispatchEvent(new Event('journal:read'))
    if (id) await router.push('/journal')
    else await refresh()
  } catch (e) {
    error.value = e.message
  }
}
function comment(p, s) {
  modal.value = { kind: 'review', program: p, reviewGroup: s }
}
async function markRead(r) {
  if (r.read || program.value.teacher_id !== profile.value.id) return
  try {
    await api('/programs/' + id + '/read?review_id=' + r.id, { method: 'POST' })
    window.dispatchEvent(new Event('journal:read'))
    await refresh()
  } catch (e) {
    error.value = e.message
  }
}
const sections = { lessons: 'Занятия', attendance: 'Посещаемость', plan: 'Тематический план', control: 'Контроль' }
let timer
let controller

const programs = computed(() =>
  visible.value.filter((p) => {
    const text = [p.teacher, p.name, ...p.schedules.map((s) => s.group)].join(' ').toLowerCase()
    return text.includes(search.value.toLowerCase().trim()) && (!pending.value || needsAttention(p))
  }),
)
const totals = computed(() => {
  const all = visible.value
  const list = all.flatMap((p) => p.schedules)
  return [
    ['Программ', all.length],
    [
      'Заполнено занятий',
      list.reduce((n, s) => n + s.completed, 0) + ' из ' + list.reduce((n, s) => n + s.due, 0),
    ],
    ['Требуют внимания', all.filter(needsAttention).length],
  ]
})
function needsAttention(p) {
  return (
    !p.schedules.length ||
    p.schedules.some((s) => s.completed < s.due || s.plan_hours !== p.hours || s.total < p.hours)
  )
}
function open(kind, edit = false) {
  modal.value = { kind, edit }
}
function select(query) {
  router.replace({ query })
}
async function refresh() {
  if (document.hidden || !route.path.startsWith('/journal')) return
  controller?.abort()
  const { signal } = (controller = new AbortController())
  try {
    if (!board.value || !id || board.value.today !== todayIn(props.settings.timezone)) {
      board.value = await api('', { signal })
    }
    if (id) {
      const query = route.query.group ? '?schedule_id=' + encodeURIComponent(route.query.group) : ''
      const detail = await api('/programs/' + id + query, { signal })
      program.value = detail
    }
    updated.value = new Date().toLocaleTimeString('ru-RU')
    error.value = ''
  } catch (e) {
    if (e.name !== 'AbortError') error.value = e.message
  }
}
async function saved(result) {
  const kind = modal.value.kind
  modal.value = null
  if (result.path) await router.replace(result)
  emit(
    'notice',
    kind === 'review' ? 'Замечание отправлено' : kind === 'print' ? 'Журнал сформирован' : 'Сохранено',
  )
  if (!result.path || result.path === '/journal/' + id) {
    await refresh()
  }
}
watch(
  () => route.fullPath,
  () => {
    if (route.name === 'journal' && route.params.id === id) void refresh()
  },
)
function refreshSettings() {
  board.value = null
  refresh()
}
onMounted(() => {
  window.addEventListener('journal:settings', refreshSettings)
  window.scrollTo({ top: 0 })
  refresh()
  timer = setInterval(() => {
    if (!modal.value) refresh()
  }, 5000)
  document.addEventListener('visibilitychange', refresh)
})
onUnmounted(() => {
  window.removeEventListener('journal:settings', refreshSettings)
  clearInterval(timer)
  controller?.abort()
  document.removeEventListener('visibilitychange', refresh)
})
</script>
<template>
  <main class="shell calendar-main journal">
    <RouterLink v-if="id" to="/journal" class="jr-back"><ArrowLeft :size="16" /> Все программы</RouterLink>
    <p v-if="error" class="form-error" role="alert">
      {{ error }} <button class="text-button" @click="refresh">Повторить</button>
    </p>
    <p v-if="!board || (id && !program)" class="state-message">{{ error ? '' : 'Загружаем журнал…' }}</p>
    <template v-else>
      <div class="calendar-title">
        <div>
          <h1>{{ program?.name || 'Журнал внеурочной деятельности' }}</h1>
          <p class="jr-sub">
            {{
              program
                ? program.teacher + ' · ' + program.hours + ' ч.'
                : control
                  ? 'Контроль заполнения по педагогам'
                  : 'Мои программы и занятия'
            }}
          </p>
        </div>
        <button v-if="!id && !control" class="button primary" @click="open('program')">
          <Plus :size="19" />Новая программа
        </button>
        <button v-else-if="manager && id" class="button primary staff-action" @click="open('review')">
          <MessageSquarePlus :size="18" />Написать замечание
        </button>
      </div>
      <div class="jr-toolbar">
        <RouterLink v-if="control" class="button secondary" to="/journal">
          <BookOpen :size="17" />Программы
        </RouterLink>
        <RouterLink v-else-if="manager" class="button staff-action" to="/journal?tab=control">
          <ClipboardCheck :size="17" />Контроль
        </RouterLink>
        <button v-if="profile.id && (!id || editable)" class="button secondary" @click="open('groups')">
          <Users :size="17" />Мои классы
        </button>
        <button v-if="id && editable" class="button secondary" @click="open('schedule')">
          <Plus :size="17" />Расписание
        </button>
        <button v-if="schedule && editable" class="button secondary" @click="open('schedule', true)">
          <Pencil :size="17" />Изменить расписание
        </button>
        <button class="button secondary" @click="open('print')"><Printer :size="17" />Печать журнала</button>
        <small class="jr-live" v-if="!error">Обновлено в {{ updated }}</small>
      </div>
      <template v-if="!id">
        <div v-if="!control" class="jr-stats">
          <div v-for="[title, value] in totals" :key="title">
            <span>{{ title }}</span
            ><strong>{{ value }}</strong>
          </div>
        </div>
        <div class="jr-line jr-tools">
          <label class="jr-search"
            ><Search :size="17" /><input
              type="search"
              v-model="search"
              aria-label="Поиск программ"
              :placeholder="manager ? 'Педагог, программа или класс' : 'Программа или класс'"
          /></label>
          <label><input type="checkbox" v-model="pending" /> Требуют внимания</label>
        </div>
        <p class="jr-muted">
          Занятия по {{ ru(board.today) }} включительно.
          <template v-if="!control">Для заполнения подтвердите тему и отметьте каждого ученика.</template>
        </p>
        <div v-if="!programs.length" class="jr-card jr-empty">
          <BookOpen :size="30" />
          <h2>{{ visible.length ? 'Нет подходящих программ' : 'Пока нет программ' }}</h2>
          <p v-if="!visible.length">Создайте программу, добавьте темы и настройте расписание для класса.</p>
        </div>
        <p v-if="control" class="jr-muted">
          Нажмите на класс, чтобы посмотреть посещаемость. В расчёт входят только занятия по сегодняшнюю дату.
        </p>
        <ControlTable v-if="control" :programs="programs" @review="comment" />
        <article v-else class="jr-card" v-for="p in programs" :key="p.id">
          <RouterLink class="jr-program" :to="'/journal/' + p.id">
            <div>
              <p>{{ p.teacher }}</p>
              <h2>{{ p.name }}</h2>
            </div>
            <span class="jr-muted">План {{ p.plan_hours }} из {{ p.hours }} ч.</span><ChevronRight :size="19" />
          </RouterLink>
          <div class="jr-line jr-actions">
            <RouterLink class="button secondary" :to="'/journal/' + p.id">Открыть программу</RouterLink>
            <button class="text-button" @click="editProgram(p)"><Pencil :size="15" /> Изменить</button>
            <button class="text-button" @click="remove(p)"><Trash2 :size="15" /> Удалить</button>
            <RouterLink v-if="p.unread" class="text-button" :to="'/journal/' + p.id + '?tab=control'"
              ><i class="jr-dot" /> Замечания</RouterLink
            >
          </div>
          <RouterLink v-if="!p.schedules.length" class="jr-row" :to="'/journal/' + p.id"
            ><span class="jr-warning">Нет расписания</span>Настроить расписание</RouterLink
          >
          <RouterLink
            v-for="s in p.schedules"
            :key="s.id"
            class="jr-row"
            :to="'/journal/' + p.id + '?group=' + s.id"
          >
            <strong>{{ s.group }} <i v-if="s.unread" class="jr-dot" title="Новое замечание" /></strong>
            <div class="jr-progress">
              {{ s.completed }} из {{ s.due }} заполнено<progress
                :max="s.due || 1"
                :value="s.completed"
              ></progress>
            </div>
            <div>
              <span :class="issue(s) ? 'jr-warning' : 'jr-ok'">{{
                issue(s) || (s.due ? 'Заполнено' : 'Занятия впереди')
              }}</span>
              <p v-if="s.first_gap">Первый пропуск · {{ ru(s.first_gap) }}</p>
              <p v-if="s.plan_hours !== p.hours">План класса · {{ s.plan_hours }} из {{ p.hours }} ч.</p>
              <p v-if="s.total < p.hours">В расписании {{ s.total }} из {{ p.hours }} ч.</p>
            </div>
            <ChevronRight :size="16" />
          </RouterLink>
        </article>
      </template>
      <template v-else>
        <div class="jr-card jr-pad">
          <div v-if="schedule" class="jr-line">
            <label
              >Класс
              <select
                :value="schedule.id"
                @change="select({ group: $event.target.value, tab: tab === 'control' ? 'lessons' : tab })"
              >
                <option v-for="s in program.schedules" :key="s.id" :value="s.id">
                  {{ s.group }} · {{ s.completed }} из {{ s.due }}
                </option>
              </select>
            </label>
            <span
              >{{ ru(schedule.start) }} – {{ ru(schedule.end) }} ·
              {{ schedule.days.map((i) => week[i]).join(', ') }} · {{ schedule.count }} ч.</span
            >
          </div>
          <template v-else>
            <div v-if="editable" class="jr-line">
              <button class="button secondary" @click="open('program', true)">
                <Pencil :size="16" />Изменить программу
              </button>
              <button class="text-button" @click="remove(program)">Удалить программу</button>
            </div>
            <p v-if="!program.schedules.length" class="jr-muted">Пока нет расписания для класса.</p>
            <RouterLink
              v-for="s in program.schedules"
              :key="s.id"
              class="jr-row"
              :to="{ path: route.path, query: { group: s.id } }"
            >
              <b>{{ s.group }} <i v-if="s.unread" class="jr-dot" /></b
              ><span>{{ ru(s.start) }} – {{ ru(s.end) }}</span> Открыть класс <ChevronRight :size="16" />
            </RouterLink>
          </template>
          <nav class="jr-tabs" aria-label="Страницы журнала">
            <button
              v-for="(title, key) in schedule ? sections : { plan: sections.plan, control: sections.control }"
              :key="key"
              :class="{ 'jr-control-tab': key === 'control', 'staff-action': manager && key === 'control' }"
              :aria-pressed="tab === key"
              @click="select({ ...route.query, tab: key })"
            >
              <ClipboardCheck v-if="key === 'control'" :size="17" />
              {{ title }}<span v-if="key === 'control' && reviews.length"> · {{ reviews.length }}</span>
            </button>
          </nav>
          <template v-if="tab === 'control'">
            <h2>Контроль</h2>
            <p v-if="!reviews.length" class="jr-muted">Замечаний по этой программе пока нет.</p>
            <article v-for="r in reviews" @click="markRead(r)" :key="r.id" class="jr-review">
              <div class="jr-line">
                <strong>{{ r.author }}</strong
                ><small
                  >{{ ru(r.created.slice(0, 10)) }} · {{ r.created.slice(11, 16) }} ·
                  {{ r.read ? 'Прочитано' : 'Не прочитано' }}</small
                >
              </div>
              <p>{{ program.schedules.find((s) => s.id === r.schedule_id)?.group }} {{ r.text }}</p>
              <button v-if="!r.read && program.teacher_id === profile.id" class="text-button">
                <i class="jr-dot" />Отметить прочитанным
              </button>
            </article>
          </template>
          <template v-else-if="tab === 'plan'">
            <div class="jr-line">
              <h2>{{ schedule?.topics ? 'Индивидуальный план' : 'План программы' }}</h2>
              <button
                v-if="editable"
                class="button secondary"
                @click="open(schedule?.topics ? 'schedule' : 'program', true)"
              >
                Изменить план
              </button>
            </div>
            <TopicPlan
              :key="schedule?.id || program.id"
              :program="program"
              :editable="editable"
              @saved="refresh"
            />
          </template>
          <Lessons
            v-else-if="schedule"
            :key="[schedule.id, schedule.start, schedule.end].join('-')"
            :program="program"
            :editable="editable"
            :today="board.today"
            :tab="tab"
            @saved="refresh"
          />
          <p v-else class="jr-muted">Добавьте расписание, чтобы начать вести журнал.</p>
        </div>
      </template>
      <JournalForm
        v-if="modal"
        :board="board"
        :program="program"
        v-bind="modal"
        @close="modal = null"
        @saved="saved"
      />
    </template>
  </main>
</template>
