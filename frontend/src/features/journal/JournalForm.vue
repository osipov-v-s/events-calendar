<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { canModerate, profile } from '../auth/session'
import { request } from '../../shared/api'
import { displayPhone } from '../users/directory'
import { api, download, post, week, topicText, parseTopics } from './journal'
import GroupFields from './GroupFields.vue'
import TopicField from './TopicField.vue'

const props = defineProps({
  kind: String,
  board: Object,
  program: Object,
  edit: Boolean,
  templates: Boolean,
  reviewGroup: Object,
})
const emit = defineEmits(['close', 'saved'])
const manager = canModerate(profile.value)
const { kind, board, program: p } = props
const s = kind === 'schedule' && props.edit ? p?.selected : null
const titles = {
  program: props.edit ? 'Изменить программу' : 'Новая программа',
  schedule: s ? 'Изменить расписание' : 'Новое расписание',
  print: 'Печать журнала',
  groups: props.templates ? 'Шаблоны классов' : 'Мои классы',
  review: 'Замечание педагогу',
}
const year = Number(board.today.slice(0, 4)) - Number(board.today.slice(5, 7) < '09')
const teachers = ref([])
const groups = ref([])
const presets = ref([])
const groupPath = props.templates
  ? '/groups?templates=true'
  : '/groups?teacher_id=' + (p?.teacher_id || profile.value.id)
const data = reactive({
  teacher_id: p?.teacher_id || (manager ? '' : profile.value.id),
  name: p?.name || '',
  hours: p?.hours || 34,
  plan: topicText(s?.topics ?? p?.topics ?? []),
  individual: !!s?.topics,
  group_id: s?.group_id || '',
  days: [...(s?.days ?? [0])],
  count: s?.count || 1,
  start: s?.start || (kind === 'print' && p?.selected?.start) || year + '-09-01',
  end: s?.end || (kind === 'print' && p?.selected?.end) || year + 1 + '-08-31',
  scope: p?.selected ? 'class' : p ? 'program' : 'all',
  fmt: 'xlsx',
  groupName: '',
  roster: '',
  comment: '',
})
const original = JSON.stringify(data)
const dirty = computed(() => kind !== 'print' && original !== JSON.stringify(data))
const busy = ref(false)
const error = ref('')
const activeGroup = computed(() => groups.value.find((g) => g.id === data.group_id))
const classList = computed(() =>
  data.roster
    .split(/\r?\n/)
    .map((s) => s.trim())
    .filter(Boolean),
)
onMounted(async () => {
  try {
    if (manager && ['program', 'print'].includes(kind)) teachers.value = await request('/users')
    if (['groups', 'schedule'].includes(kind)) {
      groups.value = await api(groupPath)
      if (!props.templates) presets.value = await api('/groups?templates=true')
    }
  } catch (e) {
    error.value = e.message
  }
})
async function save() {
  busy.value = true
  error.value = ''
  try {
    const { teacher_id, hours, name, group_id, days, count, start, end, scope, fmt } = data
    let result = {}
    if (kind === 'program') {
      const body = { teacher_id, hours, name, topics: parseTopics(data.plan), version: p?.version || 0 }
      const row = await post('/programs' + (props.edit ? '?program_id=' + p.id : ''), body)
      result = { path: '/journal/' + row.id }
    }
    if (kind === 'schedule') {
      const topics = data.individual ? parseTopics(data.plan) : null
      let group = group_id
      if (!group) {
        group = (await post(groupPath, { name: data.groupName, students: classList.value })).id
        groups.value = await api(groupPath)
        data.group_id = group
      }
      const row = await post('/programs/' + p.id + '/schedules' + (s ? '?schedule_id=' + s.id : ''), {
        group_id: group,
        days,
        count,
        start,
        end,
        topics,
        version: s?.version || 0,
      })
      result = { path: '/journal/' + p.id, query: { group: row.id } }
    }
    if (kind === 'groups') {
      const removed = activeGroup.value?.names.filter((name) => !classList.value.includes(name)) || []
      if (
        removed.length &&
        !window.confirm(
          'Убрать из списка ' +
            removed.length +
            ' уч.? ' +
            (props.templates
              ? 'Личные классы педагогов не изменятся.'
              : 'В журнале они будут отмечены как выбывшие.'),
        )
      )
        return
      await post(groupPath + (group_id ? '&group_id=' + group_id : ''), {
        name: data.groupName,
        students: classList.value,
        version: activeGroup.value?.version || 0,
      })
    }
    if (kind === 'review') {
      await post('/programs/' + p.id + '/reviews', {
        text: data.comment,
        schedule_id: props.reviewGroup?.id || p.selected?.id,
      })
    }
    if (kind === 'print') {
      const params = new URLSearchParams({ teacher_id, start, end })
      if (scope !== 'all') params.set('program_id', p.id)
      if (scope === 'class') params.set('schedule_id', p.selected.id)
      await download('/print/' + fmt + '?' + params, 'journal-' + start + '.' + fmt)
    }
    emit('saved', result)
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog v-slot="{ requestClose }" :title="titles[kind]" :busy="busy" :dirty="dirty" @close="emit('close')">
    <form class="form-stack jr-form" @submit.prevent="save">
      <label v-if="manager && ['program', 'print'].includes(kind)"
        >Педагог
        <select v-model="data.teacher_id" :disabled="!!program" required>
          <option value="" disabled>Выберите педагога</option>
          <option v-for="t in teachers" :key="t.id" :value="t.id">
            {{ t.full_name }} · {{ displayPhone(t.phone) }}
          </option>
        </select>
      </label>
      <template v-if="kind === 'program'">
        <label
          >Название программы<input
            v-model.trim="data.name"
            maxlength="160"
            required
            placeholder="Например, Робототехника"
        /></label>
        <label
          >Часов по программе<input v-model.number="data.hours" type="number" min="1" max="1000" required
        /></label>
        <TopicField v-model="data.plan" :hours="data.hours" />
      </template>
      <GroupFields
        v-if="kind === 'schedule' || kind === 'groups'"
        v-model="data"
        v-model:error="error"
        :kind="kind"
        :groups="groups"
        :presets="presets"
        :templates="templates"
        :locked="!!s"
        :active-group="activeGroup"
        :count="classList.length"
      />
      <template v-if="kind === 'print'">
        <label v-if="program"
          >Что печатать<select v-model="data.scope">
            <option v-if="program.selected" value="class">Текущий класс · {{ program.selected.group }}</option>
            <option value="program">Все классы программы</option>
            <option value="all">Все программы педагога</option>
          </select></label
        >
        <label
          >Формат<select v-model="data.fmt">
            <option value="xlsx">Excel (.xlsx)</option>
            <option value="pdf">PDF для печати</option>
            <option value="xls">Excel (.xls)</option>
          </select></label
        >
      </template>
      <div v-if="['schedule', 'print'].includes(kind)" class="form-grid">
        <label>С<input v-model="data.start" type="date" required /></label>
        <label>По<input v-model="data.end" type="date" :min="data.start" required /></label>
      </div>
      <template v-if="kind === 'schedule'">
        <div class="jr-week">
          <label v-for="(day, i) in week" :key="day"
            ><input type="checkbox" v-model="data.days" :value="i" />{{ day }}</label
          >
        </div>
        <label>Занятий в день<input v-model.number="data.count" type="number" min="1" max="10" required /></label>
        <label><input type="checkbox" v-model="data.individual" /> Индивидуальный тематический план</label>
        <TopicField v-if="data.individual" v-model="data.plan" :hours="data.hours" />
        <p v-else class="form-note">
          Используется общий план программы. Каникулы и праздники исключаются автоматически.
        </p>
      </template>
      <template v-if="kind === 'review'">
        <strong
          >{{ program.teacher }} · {{ program.name }} {{ reviewGroup?.group || program.selected?.group }}</strong
        >
        <label
          >Замечание<textarea
            v-model.trim="data.comment"
            rows="5"
            required
            maxlength="600"
            placeholder="Что нужно исправить и в каком классе"
          ></textarea>
        </label>
        <p class="form-note">
          Педагог получит уведомление. Замечание сохранится на странице «Контроль» и попадёт в печатный журнал.
        </p>
      </template>
      <p v-if="error" role="alert" class="form-error">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" @click="requestClose">Отмена</button>
        <button class="button primary" :disabled="busy || (kind === 'schedule' && !data.days.length)">
          {{
            busy
              ? 'Подождите…'
              : kind === 'print'
                ? 'Скачать журнал'
                : kind === 'review'
                  ? 'Отправить замечание'
                  : 'Сохранить'
          }}
        </button>
      </div>
    </form>
  </ModalDialog>
</template>
