<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { BellRing, X } from '@lucide/vue'
import { useRoute, useRouter } from 'vue-router'
import { canModerate, checking, clearSession, profile, refreshProfile, restoreSession, sessionError } from './features/auth/session'
import LoginPage from './features/auth/LoginPage.vue'
import OrganizationBrand from './features/organization/OrganizationBrand.vue'
import { request } from './shared/api'

const route = useRoute()
const router = useRouter()
const adminRoute = computed(() => route.name === 'admin')
const signedIn = computed(() => Boolean(profile.value) && (!adminRoute.value || profile.value.role === 'ADMIN'))
const directoryDenied = computed(() => route.name === 'users' && signedIn.value && !canModerate(profile.value))
const settings = ref(null)
const settingsError = ref('')
const mobilePush = ref(null)
const pushError = ref('')
const pushActive = ref(false)
const ping = ref(null)
let pingTimer

async function loadSettings() {
  settingsError.value = ''
  try {
    settings.value = await request('/calendar/settings', { publicRequest: true })
  } catch (error) {
    settingsError.value = error.message
  }
}

function updateOrganization(organization) {
  settings.value.organization = organization
}

function goToAssignment(event) {
  dismissPing()
  router.push({ name: 'calendar', query: { mine: '1', date: event.date, event: event.event_id } })
}

function dismissPing() {
  clearTimeout(pingTimer)
  ping.value = null
}

async function enablePush(prompt = true) {
  if (!mobilePush.value || profile.value?.id == null || !settings.value?.push_enabled) return
  pushError.value = ''
  try {
    pushActive.value = await mobilePush.value.enable(prompt)
  } catch (error) {
    pushError.value = error.message || 'Не удалось включить уведомления на телефоне.'
  }
}

async function signOut() {
  if (mobilePush.value) {
    // Выход доступен и без сети. Сброс токена в Firebase и отвязка на сервере выполняются независимо.
    await mobilePush.value.disable().catch(() => {})
  }
  dismissPing()
  clearSession()
}

watch([() => profile.value?.id, settings, mobilePush], ([userId, config, native]) => {
  pushActive.value = false
  pushError.value = ''
  if (userId != null && config?.push_enabled && native) void enablePush()
})

watch(signedIn, (active) => {
  if (active && !settings.value && settingsError.value) void loadSettings()
})

watch(directoryDenied, (denied) => {
  if (denied) void router.replace({ name: 'calendar' })
})

function refreshOnFocus() {
  if (profile.value) void refreshProfile().catch(() => {})
}

onMounted(() => {
  window.addEventListener('focus', refreshOnFocus)
  void restoreSession()
  void loadSettings()
  if (__MOBILE__ && !__MOBILE_TEST__) {
    void import('./features/notifications/nativePush')
      .then(({ setupPush }) => setupPush({
        open: goToAssignment,
        notify(event) {
          if (profile.value?.id == null) return
          window.dispatchEvent(new Event('calendar:assignment'))
          dismissPing()
          ping.value = event
          pingTimer = setTimeout(dismissPing, 9000)
        },
        isUser: () => profile.value?.id != null,
      }))
      .then((native) => { mobilePush.value = native })
      .catch(() => { pushError.value = 'Мобильные уведомления недоступны в этой сборке.' })
  }
})

onUnmounted(() => window.removeEventListener('focus', refreshOnFocus))
</script>

<template>
  <template v-if="signedIn && settings && !directoryDenied">
    <RouterView
      :key="route.name"
      :settings="settings"
      :native-push="Boolean(mobilePush)"
      :push-active="pushActive"
      :push-error="pushError"
      @sign-out="signOut"
      @enable-push="enablePush()"
      @organization-saved="updateOrganization"
    />
  </template>
  <template v-else>
    <header class="site-header">
      <div class="shell header-row">
        <RouterLink class="brand" to="/"><OrganizationBrand :organization="settings?.organization" /></RouterLink>
      </div>
    </header>
    <main v-if="checking || (signedIn && !settingsError)" class="shell state-message">Загружаем календарь…</main>
    <main v-else-if="sessionError || (signedIn && settingsError)" class="shell state-message">
      <p role="alert">{{ sessionError || settingsError }}</p>
      <button class="button secondary" @click="sessionError ? restoreSession() : loadSettings()">Повторить</button>
    </main>
    <LoginPage v-else :key="route.name" :admin="adminRoute" />
  </template>
  <div v-if="ping" class="push-toast" role="status">
    <button type="button" class="push-toast-link" @click="goToAssignment(ping)">
      <BellRing :size="21" />
      <span><strong>Новое мероприятие</strong><small>Вас добавили в мероприятие</small></span>
    </button>
    <button type="button" class="icon-button plain" aria-label="Закрыть уведомление" @click="dismissPing"><X :size="18" /></button>
  </div>
</template>
