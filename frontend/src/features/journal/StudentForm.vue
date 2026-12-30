<script setup>
import { ref } from 'vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { api, ru } from './journal'
const props = defineProps({ student: Object, schedule: Object, today: String })
const emit = defineEmits(['saved', 'close'])
// Фиксируем версию на момент открытия. Фоновое обновление не должно затереть чужие изменения.
const { group_version: version, group_id: groupId } = props.schedule
const student = props.student
const original = student?.withdrawn || props.today
const date = ref(original)
const name = ref('')
const busy = ref(false)
const error = ref('')
const restore = ref(false)
async function save() {
  if (busy.value) return
  busy.value = true
  try {
    const path = '/groups/' + groupId + '/students'
    if (student)
      await api(path + '/' + student.id, {
        method: 'PUT',
        body: { version, withdrawn: restore.value ? null : date.value },
      })
    else await api(path, { method: 'POST', body: { version, joined: date.value, name: name.value } })
    emit('saved', !student ? 'Ученик добавлен' : restore.value ? 'Выбытие отменено' : 'Дата выбытия сохранена')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <ModalDialog
    :title="student ? 'Выбытие ученика' : 'Добавить ученика'"
    :busy="busy"
    :dirty="!!name || date !== original || restore"
    @close="emit('close')"
    v-slot="{ requestClose }"
  >
    <form class="form-stack jr-form" @submit.prevent="save">
      <b v-if="student">{{ student.name }}</b>
      <label v-else>ФИО ученика<input v-model.trim="name" required maxlength="160" autocomplete="off" /></label>
      <label v-if="student?.withdrawn"
        ><input type="checkbox" v-model="restore" /> Отменить выбытие с {{ ru(student.withdrawn) }}</label
      >
      <label v-if="!restore"
        >{{ student ? 'Выбыл с' : 'Зачислен с'
        }}<input type="date" v-model="date" required :min="student?.joined || '2000-01-01'" max="2100-12-31"
      /></label>
      <p class="form-note">
        Изменится класс «{{ schedule.group }}» во всех его программах.
        <template v-if="student && !restore"
          >С этой даты вместо отметок будет видно «Выбыл». Более ранние занятия можно редактировать. Старые отметки
          сохранятся.</template
        >
        <template v-else-if="!student"
          >Ранее проведённые уроки до даты зачисления останутся без изменений.</template
        >
      </p>
      <p class="form-error" role="alert" v-if="error">{{ error }}</p>
      <div class="modal-actions">
        <button class="button secondary" type="button" @click="requestClose">Отмена</button>
        <button :disabled="busy" class="button primary">{{ student ? 'Сохранить' : 'Добавить' }}</button>
      </div>
    </form>
  </ModalDialog>
</template>
