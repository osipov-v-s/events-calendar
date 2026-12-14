<script setup>
import { computed } from 'vue'
import BrandMark from '../../shared/BrandMark.vue'
import { DEFAULT_ORGANIZATION_NAME, organizationLogoUrl } from './organizationDisplay'

const props = defineProps({ organization: Object, logoPreview: String })
const name = computed(() => props.organization?.name || DEFAULT_ORGANIZATION_NAME)
</script>

<template>
  <BrandMark :src="logoPreview ?? organizationLogoUrl(organization)" />
  <span class="brand-name" :title="name">{{ name }}</span>
</template>
