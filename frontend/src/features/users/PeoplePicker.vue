<script setup>
import { computed, ref } from 'vue'
import { ChevronDown, Search } from '@lucide/vue'

const props = defineProps({ people: Array, disabled: Boolean })
const selected = defineModel({ type: Array, default: () => [] })
const search = ref('')
const matching = computed(() => props.people.filter((person) =>
  person.full_name.toLocaleLowerCase('ru').includes(search.value.trim().toLocaleLowerCase('ru')),
))
</script>

<template>
  <div class="picker-field">
    <span class="field-label">Соорганизаторы <span class="field-hint">по желанию</span></span>
    <details v-if="!disabled" class="people-picker">
      <summary>
        <span>{{ selected.length ? `Выбрано: ${selected.length}` : 'Выберите участников' }}</span>
        <ChevronDown :size="17" />
      </summary>
      <div class="picker-body">
        <label class="picker-search">
          <Search :size="17" />
          <input v-model="search" type="search" aria-label="Найти участника по ФИО" placeholder="Поиск по ФИО" />
        </label>
        <div class="picker-results">
          <label v-for="person in matching" :key="person.id" class="picker-option">
            <input v-model="selected" type="checkbox" :value="person.id" :disabled="selected.length >= 50 && !selected.includes(person.id)" />
            <span>{{ person.full_name }}</span>
          </label>
          <p v-if="!matching.length" class="picker-empty">Подходящих пользователей нет</p>
        </div>
      </div>
    </details>
    <div v-if="selected.length" class="person-tags">
      <span v-for="person in people.filter((item) => selected.includes(item.id))" :key="person.id">{{ person.full_name }}</span>
    </div>
  </div>
</template>
