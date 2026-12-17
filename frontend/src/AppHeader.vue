<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { BellRing, CalendarDays, FileText, LogOut, Menu, Settings, UserRound, Users, X } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { canModerate } from './features/auth/session'
import { addDays, monday, todayIn, validDate } from './features/calendar/dates'
import NotificationBell from './features/notifications/NotificationBell.vue'
import OrganizationBrand from './features/organization/OrganizationBrand.vue'
import OrganizationForm from './features/organization/OrganizationForm.vue'
import ReportForm from './features/reports/ReportForm.vue'

const props = defineProps({ profile: Object, settings: Object, nativePush: Boolean, pushActive: Boolean })
const emit = defineEmits(['sign-out', 'assignment', 'enable-push', 'organization-saved', 'notice'])
const route = useRoute()
const calendarLink = computed(() => ({ name: props.profile.role === 'ADMIN' ? 'admin' : 'calendar' }))
const menuOpen = ref(false)
const menuButton = ref(null)
const navigation = ref(null)
const modal = ref(null)

function closeMenu() {
  if (!menuOpen.value) return
  menuOpen.value = false
  menuButton.value?.focus({ preventScroll: true })
}

function goToCalendar() {
  closeMenu()
  window.scrollTo({ top: 0 })
}

function closeOutside(event) {
  if (!navigation.value?.contains(event.target) && !menuButton.value?.contains(event.target)) menuOpen.value = false
}

function openReport() {
  const date = validDate(route.query.date) ? route.query.date : todayIn(props.settings.timezone)
  const start = monday(date)
  modal.value = { type: 'report', start, end: addDays(start, 6) }
}

function reportSaved() {
  modal.value = null
  emit('notice', 'Отчёт сформирован')
}

function organizationSaved(organization) {
  modal.value = null
  emit('organization-saved', organization)
}

watch(() => route.name, () => {
  menuOpen.value = false
  modal.value = null
  window.scrollTo({ top: 0 })
})
onMounted(() => {
  document.addEventListener('pointerdown', closeOutside)
  document.addEventListener('focusin', closeOutside)
})
onUnmounted(() => {
  document.removeEventListener('pointerdown', closeOutside)
  document.removeEventListener('focusin', closeOutside)
})
</script>

<template>
  <header class="site-header calendar-header" @keydown.esc="closeMenu">
    <div class="shell header-row">
      <RouterLink class="brand" :to="calendarLink" aria-label="Календарь на сегодня" @click="goToCalendar">
        <OrganizationBrand :organization="settings.organization" />
      </RouterLink>
      <div class="header-actions">
        <NotificationBell v-if="profile.id != null" @select="$emit('assignment', $event)" />
        <button
          ref="menuButton" type="button" class="button primary menu-toggle" aria-controls="main-navigation"
          :aria-expanded="menuOpen" @click="menuOpen = !menuOpen"
        >
          <X v-if="menuOpen" :size="20" /><Menu v-else :size="20" /> Меню
        </button>
        <nav ref="navigation" id="main-navigation" class="main-navigation" :class="{ 'menu-open': menuOpen }" aria-label="Разделы" @click="closeMenu">
          <RouterLink class="button header-action" :to="calendarLink" :class="{ 'current-section': route.name !== 'users' }" @click="goToCalendar">
            <CalendarDays :size="18" /> Календарь
          </RouterLink>
          <template v-if="canModerate(profile)">
            <RouterLink class="button header-action" :to="{ name: 'users' }" :class="{ 'current-section': route.name === 'users' }">
              <Users :size="18" /> Пользователи
            </RouterLink>
            <button type="button" class="button header-action" @click="openReport">
              <FileText :size="18" /> Отчётность
            </button>
          </template>
          <button
            v-if="profile.role === 'ADMIN'" type="button" class="button header-action compact-action"
            aria-label="Настройки организации" title="Настройки организации" @click="modal = { type: 'organization' }"
          >
            <Settings :size="19" /><span>Настройки организации</span>
          </button>
          <button
            v-if="profile.id != null && nativePush && settings.push_enabled && !pushActive"
            type="button" class="button header-action compact-action" aria-label="Подключить уведомления"
            title="Подключить уведомления" @click="$emit('enable-push')"
          >
            <BellRing :size="19" /><span>Подключить уведомления</span>
          </button>
          <div class="header-account"><UserRound :size="16" /><span>{{ profile.full_name }}</span></div>
          <button type="button" class="button header-action compact-action logout-button" aria-label="Выйти" title="Выйти" @click="$emit('sign-out')">
            <LogOut :size="19" /><span>Выйти</span>
          </button>
        </nav>
      </div>
    </div>
  </header>
  <ReportForm
    v-if="modal?.type === 'report' && canModerate(profile)" :start="modal.start" :end="modal.end"
    @close="modal = null" @saved="reportSaved"
  />
  <OrganizationForm
    v-if="modal?.type === 'organization' && profile.role === 'ADMIN'" :organization="settings.organization"
    @close="modal = null" @saved="organizationSaved"
  />
</template>
