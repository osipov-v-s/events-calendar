<script setup>
import { computed, onMounted, ref } from 'vue'
import { Pencil, Search, Trash2, UserPlus } from '@lucide/vue'
import { useRouter } from 'vue-router'
import { profile, refreshProfile } from '../auth/session'
import CalendarHeader from '../calendar/CalendarHeader.vue'
import DeleteUser from './DeleteUser.vue'
import UserForm from './UserForm.vue'
import { displayPhone, roleLabels, useDirectory } from './directory'

defineProps({ settings: Object, nativePush: Boolean, pushActive: Boolean, pushError: String })
defineEmits(['sign-out', 'enable-push'])

const router = useRouter()
const { people, loading, directoryError, loadPeople } = useDirectory()
const search = ref('')
const modal = ref(null)
const notice = ref('')
const matching = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('ru')
  if (!query) return people.value
  const digits = /^[0-9+()\s-]+$/.test(query)
    ? query.replace(/\D/g, '').replace(/^8(?=\d{10}$)/, '7')
    : ''
  return people.value.filter((person) => (
    person.full_name.toLocaleLowerCase('ru').includes(query) || (digits && person.phone.includes(digits))
  ))
})

function goToCalendar() {
  void router.push({ name: profile.value?.role === 'ADMIN' ? 'admin' : 'calendar' })
}

function followAssignment(event) {
  const query = event ? { mine: '1', date: event.date, event: event.id } : { mine: '1' }
  void router.push({ name: 'calendar', query })
}

function openModal(type, user) {
  notice.value = ''
  modal.value = { type, user }
}

async function finish(message, userId) {
  modal.value = null
  notice.value = message
  if (profile.value?.id === userId) await refreshProfile().catch(() => {})
  if (profile.value?.role === 'ADMIN' || profile.value?.role === 'MODERATOR') await loadPeople()
}

onMounted(loadPeople)
</script>

<template>
  <CalendarHeader
    :profile="profile" :organization="settings.organization" directory-page
    :native-push="nativePush" :push-enabled="settings.push_enabled" :push-active="pushActive"
    @today="goToCalendar" @assignment="followAssignment"
    @sign-out="$emit('sign-out')" @enable-push="$emit('enable-push')"
  />
  <main class="shell calendar-main">
    <div class="calendar-title">
      <h1>Пользователи</h1>
      <button type="button" class="button primary create-button" @click="openModal('form')">
        <UserPlus :size="19" /> Добавить пользователя
      </button>
    </div>
    <p v-if="pushError" class="form-error" role="status">{{ pushError }}</p>
    <section class="directory-panel" aria-label="Справочник пользователей" :aria-busy="loading">
      <label class="directory-search">
        <Search :size="18" />
        <input v-model="search" type="search" aria-label="Найти по ФИО или телефону" placeholder="Поиск по ФИО или телефону" />
      </label>
      <div v-if="loading" class="state-message" role="status">Загружаем пользователей…</div>
      <div v-else-if="directoryError" class="state-message" role="alert">
        <p>{{ directoryError }}</p>
        <button type="button" class="button secondary" @click="loadPeople">Повторить</button>
      </div>
      <p v-else-if="!people.length" class="state-message">Пользователей пока нет</p>
      <p v-else-if="!matching.length" class="state-message">По вашему запросу ничего не найдено</p>
      <template v-else>
        <div class="directory-grid directory-labels" aria-hidden="true">
          <span>ФИО</span><span>Телефон</span><span>Роль</span><span>Действия</span>
        </div>
        <ul class="directory-list" role="list">
          <li v-for="person in matching" :key="person.id" class="directory-grid directory-row">
            <strong class="directory-name">{{ person.full_name }}</strong>
            <span class="directory-phone">{{ displayPhone(person.phone) }}</span>
            <span class="directory-role" :class="{ 'moderator-role': person.role === 'MODERATOR' }">{{ roleLabels[person.role] }}</span>
            <div class="directory-actions">
              <button type="button" class="icon-button" :aria-label="`Редактировать ${person.full_name}`" title="Редактировать" @click="openModal('form', person)">
                <Pencil :size="17" />
              </button>
              <button type="button" class="icon-button delete-button" :aria-label="`Удалить ${person.full_name}`" title="Удалить" @click="openModal('delete', person)">
                <Trash2 :size="17" />
              </button>
            </div>
          </li>
        </ul>
      </template>
    </section>
    <p v-if="notice" class="state-message" role="status">{{ notice }}</p>
  </main>
  <UserForm
    v-if="modal?.type === 'form'" :user="modal.user" @close="modal = null"
    @saved="finish(modal.user ? 'Изменения сохранены' : 'Пользователь добавлен', $event.id)"
  />
  <DeleteUser
    v-else-if="modal?.type === 'delete'" :user="modal.user" @close="modal = null"
    @deleted="finish('Пользователь удалён', modal.user.id)"
  />
</template>

<style scoped>
.directory-panel {
  padding: 18px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--surface);
  box-shadow: var(--shadow);
}
.directory-search { display: block; position: relative; max-width: 380px; margin-bottom: 12px; }
.directory-search svg { position: absolute; top: 13px; left: 11px; color: var(--muted); pointer-events: none; }
.directory-search input {
  width: 100%; min-height: 44px; padding: 8px 10px 8px 35px; border: 1px solid #ccd4e5;
  border-radius: 9px; background: var(--soft); color: var(--ink); font: inherit;
}
.directory-grid {
  display: grid; grid-template-columns: minmax(0, 1fr) minmax(150px, .52fr) minmax(112px, .38fr) 94px;
  gap: 13px; align-items: center; padding: 9px 8px;
}
.directory-labels { color: var(--muted); font-size: 12px; font-weight: 800; }
.directory-list { list-style: none; margin: 0; padding: 0; }
.directory-row { border-top: 1px solid var(--line); font-size: 14px; }
.directory-name { overflow-wrap: anywhere; }
.directory-phone { color: var(--muted); white-space: nowrap; }
.directory-role {
  justify-self: start; padding: 4px 8px; border-radius: 7px;
  background: var(--soft); color: var(--muted); font-size: 12px; font-weight: 800;
}
.moderator-role { background: var(--accent-light); color: var(--accent-strong); }
.directory-actions { display: flex; justify-content: flex-end; gap: 6px; }
.directory-actions .delete-button { margin: 0; }
@media (max-width: 640px) {
  .directory-panel { padding: 12px; border-radius: 14px; }
  .directory-labels { display: none; }
  .directory-row { grid-template-columns: minmax(0, 1fr) auto; gap: 6px 8px; padding: 11px 0; }
  .directory-name, .directory-phone { grid-column: 1 / -1; }
  .directory-actions .icon-button { width: 42px; min-height: 42px; }
}
</style>
