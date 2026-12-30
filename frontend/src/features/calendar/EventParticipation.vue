<script setup>
import { computed, onMounted, ref } from 'vue'
import { request } from '../../shared/api'
import { profile, canModerate } from '../auth/session'
const props = defineProps({ event: Object, started: Boolean })
const emit = defineEmits(['dirty', 'replied'])
const members = [props.event.responsible, ...props.event.extra_leads, ...props.event.coorganizers].filter(Boolean)
const mine = members.some((p) => p.id === profile.value.id)
const manage = canModerate(profile.value)
const path = '/events/' + props.event.id
const answers = ref(null)
const coming = ref(null)
const reason = ref('')
const busy = ref(false)
const message = ref('')
const error = ref('')
const count = computed(() => members.filter((member) => answer(member.id).coming).length)
function answer(id) {
  return answers.value[id] || {}
}
function label(value) {
  return value == null ? 'Нет ответа' : value ? 'Приду' : 'Не приду'
}
async function load() {
  const rows = await request(path + '/responses')
  answers.value = Object.fromEntries(rows.map((r) => [r.user_id, r]))
  const own = answer(profile.value.id)
  coming.value = own.coming ?? null
  reason.value = own.reason || ''
}
onMounted(async () => {
  if (mine || manage) {
    try {
      await load()
    } catch (e) {
      error.value = e.message
    }
  }
})
async function submit() {
  busy.value = true
  error.value = message.value = ''
  try {
    const body = { coming: coming.value, reason: coming.value ? '' : reason.value.trim() }
    await request(path + '/reply', { method: 'PUT', body })
    Object.assign((answers.value[profile.value.id] ??= {}), body)
    emit('dirty', false)
    emit('replied', body.coming)
    message.value = 'Ответ сохранён'
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
function changed() {
  emit('dirty', true)
  message.value = ''
}
</script>
<template>
  <p v-if="error" class="form-error" role="alert">{{ error }}</p>
  <section v-if="answers" class="participation">
    <form v-if="mine" class="form-stack" @submit.prevent="submit" @input="changed">
      <h3>Ваше участие</h3>
      <p class="field-hint">В отчёте явка засчитывается только при ответе «Приду».</p>
      <label class="choice"
        ><input type="radio" name="coming" v-model="coming" :value="true" required /> Ознакомлен, приду</label
      >
      <label class="choice"
        ><input type="radio" name="coming" v-model="coming" :value="false" /> Ознакомлен, не приду</label
      >
      <label v-if="coming === false"
        >Почему не сможете прийти?<textarea required maxlength="500" rows="2" v-model="reason" /><small
          >Причина видна вам и модераторам.</small
        ></label
      >
      <button class="button primary" :disabled="busy || coming === null || (!coming && !reason.trim())">
        Сохранить ответ
      </button>
      <small role="status">{{ message }}</small>
    </form>
    <template v-if="manage">
      <h3>Ответы участников</h3>
      <p class="field-hint" role="status">
        {{ started ? 'Явка по ответам' : 'Подтвердили участие' }} · {{ count }} из {{ members.length }}
      </p>
      <div class="respondent" v-for="member in members" :key="member.id">
        <b>{{ member.full_name }}</b>
        <span class="reply" :class="{ yes: answer(member.id).coming, no: answer(member.id).coming === false }">
          {{ label(answer(member.id).coming) }}
        </span>
        <small v-if="answer(member.id).reason">{{ answer(member.id).reason }}</small>
      </div>
    </template>
  </section>
</template>
<style scoped>
.participation h3 {
  margin-top: 20px;
  font-size: 1.05rem;
}
.form-stack .choice,
.respondent {
  display: flex;
  align-items: center;
  gap: 10px;
}
.respondent {
  padding: 12px 0;
  flex-wrap: wrap;
  border-bottom: 1px solid #e1e7f2;
  font-size: 0.92rem;
}
.respondent b {
  flex: 1 1 140px;
  overflow-wrap: anywhere;
}
.respondent small {
  flex-basis: 100%;
  color: var(--muted);
  overflow-wrap: anywhere;
}
.reply {
  padding: 5px 10px;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: 750;
  background: #f0f3f8;
  color: var(--muted);
}
.reply.yes {
  background: #e4f6ed;
  color: #176749;
}
.reply.no {
  background: #fff0f2;
  color: var(--red);
}
</style>
