<script setup>
import { ref } from 'vue'
const props = defineProps({ options: Object, existing: Array })
const files = defineModel()
const keep = defineModel('keep')
const warning = ref('')
function select(input) {
  const batch = [...files.value, ...input.files]
  input.value = ''
  const { blocked, max_mb } = props.options
  warning.value = ''
  if (batch.length + keep.value.length > 15) warning.value = 'В одном мероприятии допускается до 15 файлов.'
  else if (
    batch.some((f) =>
      f.name
        .toLowerCase()
        .split('.')
        .slice(1)
        .some((ext) => blocked.includes(ext)),
    )
  )
    warning.value = 'Выбрано запрещённое расширение.'
  else if (batch.reduce((sum, f) => sum + f.size, 0) > max_mb * 1024 ** 2)
    warning.value = 'Размер выбранных файлов превышает лимит.'
  else files.value = batch
}
</script>
<template>
  <section v-if="options">
    <label class="button secondary file-picker"
      >Прикрепить файлы<input type="file" multiple @change="select($event.target)"
    /></label>
    <p class="field-hint">
      До {{ options.max_mb }} МБ за одно сохранение, до 15 файлов на событие.
      {{ options.blocked.length ? 'Запрещены ' + options.blocked.join(', ') : '' }}
    </p>
    <p role="alert" class="form-error" v-if="warning">{{ warning }} Файлы из последнего выбора не добавлены.</p>
    <p v-for="f in existing.filter((f) => keep.includes(f.id))" :key="f.id">
      {{ f.name }}
      <button class="text-button" type="button" @click="keep = keep.filter((id) => id !== f.id)">Убрать</button>
    </p>
    <p v-for="(file, i) in files" :key="i">
      {{ file.name }} <button class="text-button" type="button" @click="files.splice(i, 1)">Убрать</button>
    </p>
  </section>
</template>
<style scoped>
p {
  overflow-wrap: anywhere;
  margin-top: 8px;
}
</style>
