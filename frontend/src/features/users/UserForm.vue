<script setup>
import { computed, reactive, ref } from 'vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import PhoneField from '../../shared/PhoneField.vue'
import { request } from '../../shared/api'

const emit = defineEmits(['close', 'saved'])
const data = reactive({ last_name: '', first_name: '', middle_name: '', phone: '' })
const busy = ref(false)
const error = ref('')
const dirty = computed(() => Object.values(data).some(Boolean))

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const user = await request('/users', { method: 'POST', body: data })
    emit('saved', user)
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog v-slot="{ requestClose }" title="Добавить пользователя" :busy="busy" :dirty="dirty" @close="$emit('close')">
    <form class="form-stack" @submit.prevent="submit">
      <label>Фамилия<input v-model.trim="data.last_name" autocomplete="family-name" maxlength="80" required /></label>
      <label>Имя<input v-model.trim="data.first_name" autocomplete="given-name" maxlength="80" required /></label>
      <label>Отчество <span class="field-hint">если есть</span><input v-model.trim="data.middle_name" autocomplete="additional-name" maxlength="80" /></label>
      <label>Номер телефона для входа<PhoneField v-model="data.phone" /></label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="requestClose">Отмена</button>
        <button class="button primary" :disabled="busy">{{ busy ? 'Сохраняем…' : 'Добавить' }}</button>
      </div>
    </form>
  </ModalDialog>
</template>
