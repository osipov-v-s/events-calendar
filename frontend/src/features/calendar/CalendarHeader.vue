<script setup>
import { BellRing, CalendarDays, FileText, LogOut, Settings, UserRound, Users } from '@lucide/vue'
import { canModerate } from '../auth/session'
import NotificationBell from '../notifications/NotificationBell.vue'
import OrganizationBrand from '../organization/OrganizationBrand.vue'

defineProps({ profile: Object, organization: Object, nativePush: Boolean, pushEnabled: Boolean, pushActive: Boolean, directoryPage: Boolean })
defineEmits(['today', 'report', 'settings', 'sign-out', 'assignment', 'enable-push'])
</script>

<template>
  <header class="site-header calendar-header">
    <div class="shell header-row">
      <button class="brand brand-button" type="button" @click="$emit('today')">
        <OrganizationBrand :organization="organization" />
      </button>
      <div class="header-actions">
        <RouterLink v-if="directoryPage" class="button header-action" :to="{ name: profile.role === 'ADMIN' ? 'admin' : 'calendar' }">
          <CalendarDays :size="18" /> <span>Календарь</span>
        </RouterLink>
        <RouterLink v-else-if="canModerate(profile)" class="button header-action" :to="{ name: 'users' }">
          <Users :size="18" /> <span>Пользователи</span>
        </RouterLink>
        <template v-if="profile.role === 'ADMIN' && !directoryPage">
          <button type="button" class="button header-action" @click="$emit('report')"><FileText :size="18" /> <span>Отчётность</span></button>
          <button type="button" class="icon-button plain" aria-label="Настройки организации" title="Настройки организации" @click="$emit('settings')">
            <Settings :size="19" />
          </button>
        </template>
        <template v-if="profile.id != null">
          <button
            v-if="nativePush && pushEnabled && !pushActive" type="button" class="icon-button"
            aria-label="Подключить уведомления на телефоне" title="Подключить уведомления на телефоне"
            @click="$emit('enable-push')"
          ><BellRing :size="19" /></button>
          <NotificationBell @select="$emit('assignment', $event)" />
        </template>
        <div class="header-account"><UserRound :size="16" /><span>{{ profile.full_name }}</span></div>
        <button type="button" class="icon-button plain logout-button" aria-label="Выйти" title="Выйти" @click="$emit('sign-out')">
          <LogOut :size="19" />
        </button>
      </div>
    </div>
  </header>
</template>
