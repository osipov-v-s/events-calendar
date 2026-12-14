<script setup>
import { ref } from 'vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { request } from '../../shared/api'

const props = defineProps({ event: Object })
const emit = defineEmits(['close', 'deleted'])
const busy = ref(false)
const error = ref('')

async function remove() {
  busy.value = true
  error.value = ''
  try {
    await request(`/events/${props.event.id}`, { method: 'DELETE' })
    emit('deleted')
  } catch (failure) {
    if (failure.status === 404) emit('deleted')
    else error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog title="Удалить мероприятие?" :busy="busy" @close="$emit('close')">
    <p class="confirmation-copy">«{{ event.title }}» исчезнет из календаря всех участников.</p>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div class="modal-actions">
      <button type="button" class="button secondary" :disabled="busy" @click="$emit('close')">Отмена</button>
      <button type="button" class="button danger" :disabled="busy" @click="remove">{{ busy ? 'Удаляем…' : 'Удалить' }}</button>
    </div>
  </ModalDialog>
</template>
