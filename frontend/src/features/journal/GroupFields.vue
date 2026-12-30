<script setup>
import { ref } from 'vue'
import { download, post } from './journal'

const props = defineProps({
  kind: String,
  groups: Array,
  presets: Array,
  templates: Boolean,
  activeGroup: Object,
  locked: Boolean,
  count: Number,
})
const data = defineModel({ required: true })
const error = defineModel('error')
const preset = ref('')
function copyPreset() {
  const group = props.presets.find((g) => g.id === preset.value)
  data.value.groupName = group?.name || ''
  data.value.roster = (group?.names || []).join('\n')
}
const imports = ref({})
const selected = ref('')
function chooseGroup() {
  preset.value = ''
  selected.value = ''
  const group = props.groups.find((g) => g.id === data.value.group_id)
  data.value.groupName = group?.name || ''
  data.value.roster = (group?.names || []).join('\n')
}
function chooseImport() {
  data.value.groupName = selected.value
  data.value.roster = imports.value[selected.value].join('\n')
}
async function loadExcel(input) {
  if (!input.files[0]) return
  error.value = ''
  try {
    imports.value = await post('/import/classes', input.files[0])
    selected.value = Object.keys(imports.value)[0]
    chooseImport()
  } catch (e) {
    error.value = e.message
  }
  input.value = ''
}
</script>
<template>
  <p v-if="kind === 'schedule' && !locked" class="form-note">
    Выберите личный класс или создайте копию школьного шаблона.
  </p>
  <label
    >Класс или группа
    <select v-model="data.group_id" :disabled="locked" @change="chooseGroup">
      <option value="">{{ templates ? 'Новый шаблон' : 'Создать новый класс' }}</option>
      <option v-for="g in groups" :key="g.id" :value="g.id">{{ g.name }} · {{ g.count }} уч.</option>
    </select>
  </label>
  <template v-if="kind === 'groups' || !data.group_id">
    <template v-if="!templates && !data.group_id">
      <label
        >Школьный шаблон<select v-model="preset" @change="copyPreset">
          <option value="">Составить вручную</option>
          <option v-for="g in presets" :value="g.id" :key="g.id">{{ g.name }} · {{ g.count }} уч.</option>
        </select></label
      >
      <p class="form-note">Изменения останутся в личном списке. Школьный шаблон не изменится.</p></template
    >
    <div class="jr-line">
      <label class="button secondary file-picker"
        >Импорт из Excel<input type="file" accept=".xls,.xlsx" @change="loadExcel($event.target)"
      /></label>
      <button
        type="button"
        class="text-button"
        @click="download('/template', 'classes.xls').catch((e) => (error = e.message))"
      >
        Образец XLS
      </button>
    </div>
    <label v-if="selected"
      >Класс из файла<select v-model="selected" @change="chooseImport">
        <option v-for="(_, name) in imports" :key="name">{{ name }}</option>
      </select></label
    >
    <label>Название класса<input v-model.trim="data.groupName" maxlength="60" required placeholder="5А" /></label>
    <label
      >Ученики · {{ count
      }}<textarea
        v-model="data.roster"
        rows="6"
        :required="!activeGroup"
        placeholder="Одно ФИО в строке"
      ></textarea>
    </label>
    <p v-if="activeGroup && !templates" class="form-note">
      Список используется во всех расписаниях этого класса. Убранные или переименованные ученики останутся в
      истории со статусом «выбыл».
    </p>
  </template>
</template>
