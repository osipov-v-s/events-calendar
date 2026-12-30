<script setup>
import { computed, ref } from 'vue'
import { parseTopics, post, topicText } from './journal'
const model = defineModel()
defineProps({ hours: Number })
const error = ref('')
const total = computed(() => {
  try {
    return parseTopics(model.value).reduce((a, t) => a + t.hours, 0)
  } catch {
    return 'Проверьте часы'
  }
})
async function upload(input) {
  const file = input.files[0]
  if (!file) return
  error.value = ''
  try {
    model.value = topicText(await post('/import/topics', file))
  } catch (e) {
    error.value = e.message
  }
  input.value = ''
}
</script>
<template>
  <div class="jr-topics">
    <div class="jr-line">
      <b>Темы · {{ total }} из {{ hours }} ч.</b>
      <label class="button secondary file-picker"
        >Загрузить Excel<input type="file" accept=".xls,.xlsx" @change="upload($event.target)"
      /></label>
    </div>
    <p>Одна тема на строку. Вставьте из Excel две колонки — тему и часы. По умолчанию на тему отводится 1 час.</p>
    <textarea
      v-model="model"
      aria-label="Темы программы"
      rows="7"
      placeholder="Знакомство с курсом&#10;Практическая работа;2"
    ></textarea>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
  </div>
</template>
