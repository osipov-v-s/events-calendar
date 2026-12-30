<script setup>
import { computed, onMounted, ref } from 'vue'
import { request } from '../../shared/api'
import ModalDialog from '../../shared/ModalDialog.vue'
defineEmits(['close'])
const options = ref()
const types = ref([])
const draft = ref()
const original = ref('')
const busy = ref(false)
const error = ref('')
const note = ref('')
const dirty = computed(() => !!draft.value || JSON.stringify(options.value) !== original.value)
async function run(action) {
  busy.value = true
  error.value = note.value = ''
  try {
    await action()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
onMounted(() =>
  run(async () => {
    const { enabled, max_mb, blocked, kinds } = await request('/calendar/options')
    options.value = { enabled, max_mb, blocked: blocked.join(', ') }
    original.value = JSON.stringify(options.value)
    types.value = kinds
  }),
)
function saved() {
  note.value = 'Сохранено'
  window.dispatchEvent(new Event('calendar:options'))
}
function saveOptions() {
  run(async () => {
    const body = { ...options.value, blocked: options.value.blocked.split(/[\s,;]+/).filter(Boolean) }
    await request('/calendar/options', { method: 'PUT', body })
    original.value = JSON.stringify(options.value)
    saved()
  })
}
function saveType() {
  run(async () => {
    const body = draft.value
    const type = await request('/calendar/types' + (body.id ? '?kind_id=' + body.id : ''), {
      method: 'POST',
      body,
    })
    if (body.id) types.value = types.value.map((t) => (t.id === type.id ? type : t))
    else types.value.push(type)
    draft.value = null
    saved()
  })
}
function remove(t) {
  if (!window.confirm('Убрать тип «' + t.name + '» из палитры?')) return
  run(async () => {
    await request('/calendar/types/' + t.id, { method: 'DELETE' })
    types.value = types.value.filter((x) => x.id !== t.id)
    saved()
  })
}
</script>
<template>
  <ModalDialog title="Типы событий и вложения" :dirty="dirty" :busy="busy" @close="$emit('close')">
    <div class="form-stack" v-if="options">
      <form class="form-stack" @submit.prevent="saveOptions">
        <label class="check"><input type="checkbox" v-model="options.enabled" /> Включить цветовую палитру</label>
        <label>Запрещённые расширения<input v-model="options.blocked" placeholder="exe, cmd, bat" /></label>
        <label
          >Объём новых вложений за одно сохранение, МБ<input
            type="number"
            min="1"
            max="50"
            required
            v-model.number="options.max_mb"
        /></label>
        <button class="button primary" :disabled="busy || original === JSON.stringify(options)">
          Сохранить настройки
        </button>
      </form>
      <strong>Типы мероприятий</strong>
      <p class="field-hint">Типы с событиями за последние 90 дней или в будущем нельзя удалить.</p>
      <template v-if="!draft">
        <div v-for="t in types" :key="t.id" class="kind-line">
          <span :style="{ borderLeft: '6px solid ' + t.color, paddingLeft: '10px' }"
            >{{ t.name }}<small>{{ t.reportable ? 'В отчётах' : 'Без отчётов' }}</small></span
          >
          <button class="text-button" @click="draft = { ...t }">Изменить</button>
          <button class="text-button" :disabled="busy" @click="remove(t)">Удалить</button>
        </div>
        <button class="button secondary" @click="draft = { name: '', color: '#395fe2', reportable: true }">
          Добавить тип
        </button>
      </template>
      <form v-else class="form-stack" @submit.prevent="saveType">
        <label>Название типа<input required maxlength="60" v-model.trim="draft.name" /></label>
        <label>Цвет<input type="color" v-model="draft.color" /></label>
        <label class="check"><input type="checkbox" v-model="draft.reportable" /> Участвует в отчётах</label>
        <div class="modal-actions">
          <button type="button" class="button secondary" @click="draft = null">Отмена</button
          ><button class="button primary" :disabled="busy">Сохранить тип</button>
        </div>
      </form>
    </div>
    <p role="alert" v-if="error" class="form-error">{{ error }}</p>
    <p role="status" v-else class="field-hint">{{ note }}</p>
  </ModalDialog>
</template>
<style scoped>
.kind-line,
.form-stack .check {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.kind-line span {
  flex: 1;
  overflow-wrap: anywhere;
}
.kind-line small {
  display: block;
  color: #63728c;
}
</style>
