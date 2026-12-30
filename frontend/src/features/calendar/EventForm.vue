<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import ModalDialog from '../../shared/ModalDialog.vue'
import { request } from '../../shared/api'
import EventFiles from './EventFiles.vue'
import { readBase64 } from '../../shared/readBase64'
import PeoplePicker from '../users/PeoplePicker.vue'
import { useDirectory } from '../users/directory'
import { timeShort } from './dates'

const props = defineProps({
  date: String,
  minDate: String,
  event: Object,
  now: String,
  dateLocked: Boolean,
  options: Object,
})
const emit = defineEmits(['close', 'saved'])
const { people, loading, directoryError, loadPeople } = useDirectory()
const event = props.event
const keepAssignment = event && !event.responsible
const data = reactive({
  date: props.date,
  kind_id: event?.kind?.id ?? null,
  extra_lead_ids: event?.extra_leads.map((p) => p.id) ?? [],
  keep_files: event?.files.map((f) => f.id) ?? [],
  title: event?.title ?? '',
  location: event?.location ?? '',
  start_time: event ? timeShort(event.start_time) : '',
  end_time: event ? timeShort(event.end_time) : '',
  responsible_id: event?.responsible?.id ?? '',
  coorganizer_ids: event?.coorganizers.map((person) => person.id) ?? [],
  description: event?.description ?? '',
})
const selectedType = computed(() => props.options?.kinds.find((t) => t.id === data.kind_id))
const files = ref([])
const initial = JSON.stringify(data)
const busy = ref(false)
const error = ref('')
const dirty = computed(() => files.value.length > 0 || JSON.stringify(data) !== initial)
const invalidPast = computed(
  () => props.minDate && data.date && data.date < props.minDate && data.date !== event?.date,
)
const resetsCompletion = computed(
  () => event?.is_held && data.start_time && `${data.date}T${data.start_time}` > props.now,
)
const otherPeople = computed(() => people.value.filter((person) => person.id !== data.responsible_id))

onMounted(loadPeople)
watch(
  () => data.responsible_id,
  (id) => {
    data.extra_lead_ids = data.extra_lead_ids.filter((uid) => uid !== id)
    data.coorganizer_ids = data.coorganizer_ids.filter((userId) => userId !== id)
  },
)

async function submit() {
  if (invalidPast.value || busy.value) return
  error.value = ''
  if (data.end_time <= data.start_time) {
    error.value = 'Время окончания должно быть позже времени начала.'
    return
  }
  busy.value = true
  try {
    const uploads = await Promise.all(
      files.value.map(async (file) => ({ name: file.name, data: await readBase64(file) })),
    )
    const saved = await request(event ? `/events/${event.id}` : '/events', {
      method: event ? 'PUT' : 'POST',
      body: { ...data, uploads, responsible_id: data.responsible_id || null },
    })
    emit('saved', saved)
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <ModalDialog
    v-slot="{ requestClose }"
    :title="event ? 'Редактировать мероприятие' : 'Новое мероприятие'"
    :busy="busy"
    :dirty="dirty"
    @close="$emit('close')"
  >
    <form class="form-stack" @submit.prevent="submit">
      <label
        >Название<input
          v-model.trim="data.title"
          placeholder="Например, собрание команды"
          maxlength="160"
          required
      /></label>
      <label v-if="options?.enabled"
        >Тип мероприятия
        <span class="type-choice">
          <span
            class="swatch"
            aria-hidden="true"
            :style="{ backgroundColor: selectedType?.color || '#dce1ed' }"
          ></span>
          <select v-model="data.kind_id">
            <option :value="null">Без типа</option>
            <option
              v-for="t in options.kinds"
              :key="t.id"
              :value="t.id"
              :style="{ backgroundColor: 'color-mix(in srgb, ' + t.color + ' 18%, white)' }"
            >
              {{ t.name }}
            </option>
          </select>
        </span></label
      >
      <div class="form-grid event-schedule">
        <label
          >Дата<input
            v-model="data.date"
            type="date"
            :min="event?.date < minDate ? undefined : minDate"
            :disabled="dateLocked"
            required
        /></label>
        <label>Начало<input v-model="data.start_time" type="time" required /></label>
        <label>Окончание<input v-model="data.end_time" type="time" required /></label>
      </div>
      <p v-if="dateLocked" class="form-note">
        Настройки организации запрещают переносить мероприятия с прошедших дней.
      </p>
      <p v-if="invalidPast" class="form-error" role="alert">Выберите сегодняшний или будущий день.</p>
      <p v-if="resetsCompletion" class="form-note">
        При переносе в будущее отметка «Мероприятие проведено» сбросится.
      </p>
      <label
        >Место проведения<input
          v-model.trim="data.location"
          placeholder="Например, кабинет 204"
          maxlength="240"
          required
      /></label>
      <div v-if="directoryError" class="form-error" role="alert">
        {{ directoryError }} <button type="button" class="text-button" @click="loadPeople">Повторить</button>
      </div>
      <p v-else-if="!loading && !people.length && !keepAssignment" class="form-note">
        Добавьте хотя бы одного пользователя, чтобы назначить ответственного.
      </p>
      <label>
        Ответственный
        <select v-model="data.responsible_id" :disabled="loading || !people.length" :required="!keepAssignment">
          <option v-if="keepAssignment" value="">Оставить без изменений</option>
          <option v-else value="" disabled>
            {{ loading ? 'Загружаем пользователей…' : 'Выберите пользователя' }}
          </option>
          <option v-for="person in people" :key="person.id" :value="person.id">{{ person.full_name }}</option>
        </select>
      </label>
      <PeoplePicker
        v-model="data.extra_lead_ids"
        label="Другие ответственные"
        :people="otherPeople.filter((p) => !data.coorganizer_ids.includes(p.id))"
        :disabled="!people.length"
      />
      <PeoplePicker
        v-model="data.coorganizer_ids"
        :people="otherPeople.filter((p) => !data.extra_lead_ids.includes(p.id))"
        :disabled="!people.length"
      />
      <label
        >Описание <span class="field-hint">по желанию</span
        ><textarea v-model.trim="data.description" rows="3" maxlength="4000" />
      </label>
      <EventFiles
        :options="options"
        :existing="event?.files || []"
        v-model="files"
        v-model:keep="data.keep_files"
      />
      <p
        v-if="event && (event.date !== data.date || timeShort(event.start_time) !== data.start_time)"
        class="form-note"
      >
        При переносе начала участникам нужно будет ответить заново.
      </p>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="modal-actions">
        <button type="button" class="button secondary" :disabled="busy" @click="requestClose">Отмена</button>
        <button
          class="button primary"
          :disabled="busy || loading || !!directoryError || invalidPast || (event ? !dirty : !people.length)"
        >
          {{ busy ? 'Сохраняем…' : event ? 'Сохранить изменения' : 'Создать мероприятие' }}
        </button>
      </div>
    </form>
  </ModalDialog>
</template>

<style scoped>
.type-choice {
  display: block;
  position: relative;
}
.form-stack .type-choice select {
  padding-left: 40px;
}
.swatch {
  position: absolute;
  border-radius: 6px;
  left: 13px;
  top: 50%;
  transform: translateY(-50%);
  width: 17px;
  height: 17px;
  box-shadow: inset 0 0 0 1px #0002;
  pointer-events: none;
}
</style>
