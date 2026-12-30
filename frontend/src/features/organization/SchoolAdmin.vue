<script setup>
import { ref } from 'vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import OrganizationForm from './OrganizationForm.vue'
import CalendarOptions from '../calendar/CalendarOptions.vue'
import SchoolCalendar from '../journal/SchoolCalendar.vue'
import JournalForm from '../journal/JournalForm.vue'
import { api } from '../journal/journal'
import '../journal/journal.css'
defineProps({ organization: Object })
const emit = defineEmits(['saved', 'close'])
const page = ref('')
const board = ref(null)
const error = ref('')
async function journal(section) {
  try {
    board.value = await api()
    page.value = section
  } catch (e) {
    error.value = e.message
  }
}
function saved() {
  window.dispatchEvent(new Event('journal:settings'))
  emit('close')
}
</script>
<template>
  <ModalDialog v-if="!page" title="Администрирование школы" @close="emit('close')">
    <div class="form-stack">
      <strong>Школа</strong>
      <button class="button staff-action" @click="page = 'brand'">Название и логотип</button>
      <strong>Календарь</strong>
      <button class="button staff-action" @click="page = 'rules'">Работа с событиями</button>
      <button class="button staff-action" @click="page = 'options'">Типы событий и вложения</button>
      <strong>Журнал</strong>
      <button class="button staff-action" @click="journal('groups')">Шаблоны классов</button>
      <button class="button staff-action" @click="journal('school')">Каникулы, праздники и печать</button>
      <p v-if="error" class="form-error">{{ error }}</p>
    </div>
  </ModalDialog>
  <OrganizationForm
    v-else-if="page === 'brand' || page === 'rules'"
    :organization="organization"
    :rules="page === 'rules'"
    @saved="emit('saved', $event)"
    @close="page = ''"
  />
  <CalendarOptions v-else-if="page === 'options'" @close="page = ''" />
  <SchoolCalendar v-else-if="page === 'school'" :board="board" @close="page = ''" />
  <JournalForm v-else :kind="page" templates :board="board" @saved="saved" @close="page = ''" />
</template>
