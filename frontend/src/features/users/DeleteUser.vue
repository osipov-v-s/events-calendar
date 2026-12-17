<script setup>
import { ref } from 'vue'
import { request } from '../../shared/api'
import ModalDialog from '../../shared/ModalDialog.vue'

const props = defineProps({ user: Object })
const emit = defineEmits(['close', 'deleted'])
const busy = ref(false)
const error = ref('')

async function remove() {
  busy.value = true
  error.value = ''
  try {
    await request(`/users/${props.user.id}`, { method: 'DELETE' })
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
  <ModalDialog v-slot="{ requestClose }" title="Удалить пользователя?" :busy="busy" @close="$emit('close')">
    <form class="form-stack" @submit.prevent="remove">
      <p class="confirmation-copy">{{ user.full_name }} потеряет доступ к календарю. История участия в мероприятиях сохранится в отчётах.</p>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="requestClose">Отмена</button>
        <button class="button danger" :disabled="busy">
          {{ busy ? 'Удаляем…' : 'Удалить' }}
        </button>
      </div>
    </form>
  </ModalDialog>
</template>
