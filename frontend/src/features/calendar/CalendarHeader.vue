<script setup>
import { BellRing, FileText, LogOut, Settings, UserPlus, UserRound } from '@lucide/vue'
import NotificationBell from '../notifications/NotificationBell.vue'
import OrganizationBrand from '../organization/OrganizationBrand.vue'

defineProps({ profile: Object, organization: Object, nativePush: Boolean, pushEnabled: Boolean, pushActive: Boolean })
defineEmits(['today', 'add-user', 'report', 'settings', 'sign-out', 'assignment', 'enable-push'])
</script>

<template>
  <header class="site-header calendar-header">
    <div class="shell header-row">
      <button class="brand brand-button" type="button" @click="$emit('today')">
        <OrganizationBrand :organization="organization" />
      </button>
      <div class="header-actions">
        <template v-if="profile.role === 'ADMIN'">
          <button type="button" class="button header-action" @click="$emit('add-user')"><UserPlus :size="18" /> <span>Добавить пользователя</span></button>
          <button type="button" class="button header-action" @click="$emit('report')"><FileText :size="18" /> <span>Отчётность</span></button>
          <button type="button" class="icon-button plain" aria-label="Настройки организации" title="Настройки организации" @click="$emit('settings')">
            <Settings :size="19" />
          </button>
        </template>
        <template v-else>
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
