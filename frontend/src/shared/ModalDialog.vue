<script setup>
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { X } from '@lucide/vue'

const props = defineProps({ title: String, busy: Boolean, dirty: Boolean })
const emit = defineEmits(['close'])
const dialog = ref()
const closeButton = ref()
const confirming = ref(false)
const continueButton = ref()
let previousFocus
let formFocus

onMounted(() => {
  previousFocus = document.activeElement
  dialog.value.showModal()
  document.body.classList.add('modal-open')
})

onUnmounted(() => {
  document.body.classList.remove('modal-open')
  if (previousFocus?.isConnected) previousFocus.focus({ preventScroll: true })
})

async function requestClose() {
  if (props.busy) return
  if (!props.dirty) {
    emit('close')
    return
  }
  confirming.value = true
  await nextTick()
  continueButton.value?.focus()
}

async function continueEditing() {
  confirming.value = false
  await nextTick()
  const target = formFocus?.isConnected ? formFocus : closeButton.value
  target?.focus({ preventScroll: true })
}

function rememberFormFocus(event) {
  formFocus = event.target
}
</script>

<template>
  <dialog
    ref="dialog"
    class="modal"
    aria-labelledby="modal-title"
    @cancel.prevent="confirming ? continueEditing() : requestClose()"
  >
    <div class="modal-panel">
      <header class="modal-head">
        <h2 id="modal-title">{{ confirming ? 'Закрыть без сохранения?' : title }}</h2>
        <slot v-if="!confirming" name="actions" />
        <button ref="closeButton" v-show="!confirming" class="icon-button plain" type="button" aria-label="Закрыть" :disabled="busy" @click="requestClose">
          <X :size="21" />
        </button>
      </header>
      <div v-show="!confirming" @focusin="rememberFormFocus">
        <slot :request-close="requestClose" />
      </div>
      <template v-if="confirming">
        <p class="confirmation-copy">Изменения в форме будут потеряны.</p>
        <div class="modal-actions">
          <button ref="continueButton" class="button secondary" type="button" @click="continueEditing">Продолжить редактирование</button>
          <button class="button danger" type="button" @click="$emit('close')">Закрыть без сохранения</button>
        </div>
      </template>
    </div>
  </dialog>
</template>
