<script setup>
import { computed, reactive, ref } from 'vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import PhoneField from '../../shared/PhoneField.vue'
import { request } from '../../shared/api'
import { displayPhone, roleLabels } from './directory'

const props = defineProps({ user: Object })
const emit = defineEmits(['close', 'saved'])
const original = {
  last_name: props.user?.last_name ?? '',
  first_name: props.user?.first_name ?? '',
  middle_name: props.user?.middle_name ?? '',
  phone: props.user ? displayPhone(props.user.phone) : '',
  role: props.user?.role ?? 'USER',
  password: '',
}
const data = reactive({ ...original })
const busy = ref(false)
const error = ref('')
const dirty = computed(() => Object.keys(original).some((field) => data[field] !== original[field]))
const passwordRequired = computed(() => data.role === 'MODERATOR' && original.role !== 'MODERATOR')

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const body = { ...data, password: data.role === 'MODERATOR' && data.password ? data.password : undefined }
    const user = await request(props.user ? `/users/${props.user.id}` : '/users', {
      method: props.user ? 'PUT' : 'POST', body,
    })
    emit('saved', user)
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog v-slot="{ requestClose }" :title="user ? 'Редактировать пользователя' : 'Добавить пользователя'" :busy="busy" :dirty="dirty" @close="$emit('close')">
    <form class="form-stack" @submit.prevent="submit">
      <label>Фамилия<input v-model.trim="data.last_name" autocomplete="family-name" maxlength="80" required /></label>
      <label>Имя<input v-model.trim="data.first_name" autocomplete="given-name" maxlength="80" required /></label>
      <label>Отчество <span class="field-hint">если есть</span><input v-model.trim="data.middle_name" autocomplete="additional-name" maxlength="80" /></label>
      <label>Номер телефона для входа<PhoneField v-model="data.phone" /></label>
      <label>Роль
        <select v-model="data.role">
          <option v-for="(label, role) in roleLabels" :key="role" :value="role">{{ label }}</option>
        </select>
      </label>
      <label v-if="data.role === 'MODERATOR'">{{ passwordRequired ? 'Пароль модератора' : 'Новый пароль' }}
        <span class="field-hint">{{ passwordRequired ? 'от 6 символов' : 'от 6 символов, только для смены пароля' }}</span>
        <input v-model="data.password" type="password" autocomplete="new-password" minlength="6" maxlength="256" :required="passwordRequired" />
      </label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="requestClose">Отмена</button>
        <button class="button primary" :disabled="busy">{{ busy ? 'Сохраняем…' : user ? 'Сохранить' : 'Добавить' }}</button>
      </div>
    </form>
  </ModalDialog>
</template>
