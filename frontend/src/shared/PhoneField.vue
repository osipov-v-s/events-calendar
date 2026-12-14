<script setup>
import { vMaska } from 'maska/vue'

const phone = defineModel({ type: String, default: '' })
defineProps({ autofocus: Boolean })

function pasteNumber(event) {
  const digits = event.clipboardData.getData('text').replace(/\D/g, '')
  if (digits.length !== 10 && !/^[78]\d{10}$/.test(digits)) return
  event.preventDefault()
  const local = digits.slice(-10)
  phone.value = `+7 (${local.slice(0, 3)}) ${local.slice(3, 6)}-${local.slice(6, 8)}-${local.slice(8)}`
}
</script>

<template>
  <input
    v-model="phone"
    v-maska="'+7 (###) ###-##-##'"
    type="tel"
    inputmode="tel"
    autocomplete="tel"
    placeholder="+7 (___) ___-__-__"
    minlength="18"
    :autofocus="autofocus"
    required
    @paste="pasteNumber"
  />
</template>
