<script setup>
import { computed, onUnmounted, reactive, ref, shallowRef } from 'vue'
import { Upload } from '@lucide/vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { request } from '../../shared/api'
import { readBase64 } from '../../shared/readBase64'
import OrganizationBrand from './OrganizationBrand.vue'
import { DEFAULT_ORGANIZATION_NAME } from './organizationDisplay'

const props = defineProps({ organization: Object, rules: Boolean })
const emit = defineEmits(['close', 'saved'])
const initialName = props.organization?.name || DEFAULT_ORGANIZATION_NAME
const name = ref(initialName)
const initialRestrictions = {
  block_past_deletion: props.organization?.block_past_deletion ?? false,
  block_past_creation: props.organization?.block_past_creation ?? false,
}
const restrictions = reactive({ ...initialRestrictions })
const file = shallowRef(null)
const preview = ref()
const removeLogo = ref(false)
const busy = ref(false)
const error = ref('')
const dirty = computed(
  () =>
    name.value !== initialName ||
    Boolean(file.value) ||
    removeLogo.value ||
    Object.keys(initialRestrictions).some((key) => restrictions[key] !== initialRestrictions[key]),
)
const draftOrganization = computed(() => ({ ...props.organization, name: name.value }))

function releasePreview() {
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = undefined
}
onUnmounted(releasePreview)

function selectLogo(event) {
  const selected = event.target.files?.[0]
  event.target.value = ''
  if (!selected) return
  if (selected.size > 1024 * 1024) {
    error.value = 'Размер логотипа должен быть не больше 1 МБ.'
    return
  }
  error.value = ''
  releasePreview()
  file.value = selected
  preview.value = URL.createObjectURL(selected)
  removeLogo.value = false
}

function clearLogo() {
  releasePreview()
  file.value = null
  removeLogo.value = Boolean(props.organization?.logo_version)
  error.value = ''
}

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const body = { name: name.value }
    for (const key of Object.keys(initialRestrictions)) {
      if (restrictions[key] !== initialRestrictions[key]) body[key] = restrictions[key]
    }
    if (file.value) body.logo = await readBase64(file.value)
    else if (removeLogo.value) body.logo = null
    const organization = await request('/organization', { method: 'PUT', body })
    emit('saved', organization)
  } catch (failure) {
    error.value = failure.message || 'Не удалось сохранить настройки организации.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog
    v-slot="{ requestClose }"
    :title="rules ? 'Работа с событиями' : 'Настройки организации'"
    :busy="busy"
    :dirty="dirty"
    @close="$emit('close')"
  >
    <form class="form-stack" @submit.prevent="submit">
      <template v-if="!rules"
        ><label>
          Название организации
          <input v-model.trim="name" maxlength="100" autocomplete="organization" :disabled="busy" required />
        </label>
        <div class="organization-logo-field">
          <span class="field-label">Логотип</span>
          <div class="brand organization-preview">
            <OrganizationBrand :organization="draftOrganization" :logo-preview="removeLogo ? '' : preview" />
          </div>
          <div class="logo-actions">
            <label class="button secondary file-picker">
              <Upload :size="17" /> Выбрать файл
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                aria-label="Выбрать файл логотипа"
                :disabled="busy"
                @change="selectLogo"
              />
            </label>
            <button
              v-if="file || (organization?.logo_version && !removeLogo)"
              type="button"
              class="button secondary"
              :disabled="busy"
              @click="clearLogo"
            >
              Убрать логотип
            </button>
          </div>
          <p class="field-hint logo-hint">{{ file?.name || 'PNG, JPG или WebP до 1 МБ' }}</p>
        </div>
      </template>
      <fieldset v-else class="event-restrictions" :disabled="busy">
        <legend>Работа с событиями</legend>
        <label>
          <input v-model="restrictions.block_past_deletion" type="checkbox" />
          Запретить удалять мероприятия за прошедшие дни
        </label>
        <label>
          <input v-model="restrictions.block_past_creation" type="checkbox" />
          Запретить создавать мероприятия в прошедшие дни
        </label>
        <p class="field-hint">Ограничения действуют для администратора и модераторов.</p>
      </fieldset>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="requestClose">Отмена</button>
        <button class="button primary" :disabled="busy || !dirty">{{ busy ? 'Сохраняем…' : 'Сохранить' }}</button>
      </div>
    </form>
  </ModalDialog>
</template>
