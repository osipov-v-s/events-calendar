<script setup>
import { ref, watch } from 'vue'
import { CalendarDays } from '@lucide/vue'

const props = defineProps({ src: String })
const failed = ref(false)
watch(() => props.src, () => { failed.value = false })
</script>

<template>
  <span class="brand-mark" :class="{ 'brand-image': src && !failed }" aria-hidden="true">
    <img v-if="src && !failed" :src="src" alt="" @error="failed = true" />
    <CalendarDays v-else :size="22" :stroke-width="2.2" />
  </span>
</template>
