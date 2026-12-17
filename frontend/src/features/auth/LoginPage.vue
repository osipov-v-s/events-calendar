<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { ArrowLeft, ArrowRight, CalendarDays, LockKeyhole } from '@lucide/vue'
import PhoneField from '../../shared/PhoneField.vue'
import { signIn } from './session'

const props = defineProps({ admin: Boolean })
const phone = ref('')
const login = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)
const needsPassword = ref(false)
const moderatorPasswordField = ref(null)
const heading = computed(() => props.admin ? 'Вход для администратора' : 'Вход в календарь')

watch(phone, () => {
  needsPassword.value = false
  password.value = ''
  error.value = ''
})

async function submit() {
  error.value = ''
  busy.value = true
  try {
    if (props.admin) await signIn('admin', { login: login.value, password: password.value })
    else await signIn('phone', { phone: phone.value, password: needsPassword.value ? password.value : undefined })
  } catch (failure) {
    if (!props.admin && failure.status === 403) {
      needsPassword.value = true
      await nextTick()
      moderatorPasswordField.value?.focus()
      return
    }
    error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="login-page">
    <section class="login-card">
      <div class="login-copy">
        <span class="login-icon"><LockKeyhole v-if="admin" :size="24" /><CalendarDays v-else :size="24" /></span>
        <h1>{{ heading }}</h1>
        <p>{{ admin ? 'Введите логин и пароль администратора.' : 'Введите номер телефона, который зарегистрировал администратор.' }}</p>
        <form class="form-stack" @submit.prevent="submit">
          <template v-if="admin">
            <label>Логин<input v-model.trim="login" autocomplete="username" maxlength="100" required /></label>
            <label>Пароль<input v-model="password" type="password" autocomplete="current-password" maxlength="256" required /></label>
          </template>
          <template v-else>
            <label>Номер телефона<PhoneField v-model="phone" /></label>
            <label v-if="needsPassword">Пароль модератора
              <input ref="moderatorPasswordField" v-model="password" type="password" autocomplete="current-password" maxlength="256" required />
            </label>
          </template>
          <p v-if="error" role="alert" class="form-error">{{ error }}</p>
          <button class="button primary login-button" :disabled="busy">{{ busy ? 'Входим…' : 'Войти' }}<ArrowRight :size="19" /></button>
        </form>
        <RouterLink v-if="admin" class="login-link" to="/"><ArrowLeft :size="16" /> Вход по телефону</RouterLink>
        <RouterLink v-else class="login-link" to="/admin"><LockKeyhole :size="16" /> Вход для администратора</RouterLink>
      </div>
      <div class="login-art" aria-hidden="true">
        <div class="art-orbit art-orbit-outer"></div>
        <div class="art-orbit art-orbit-inner"></div>
        <div class="art-calendar">
          <div class="art-calendar-head"><CalendarDays :size="23" /><span></span></div>
          <div class="art-calendar-grid"><i v-for="n in 21" :key="n" :class="{ 'art-accent': n === 10 || n === 18 }"></i></div>
        </div>
        <div class="art-spark">✦</div>
      </div>
    </section>
  </main>
</template>
