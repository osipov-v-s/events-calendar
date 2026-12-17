const dayName = new Intl.DateTimeFormat('ru-RU', { weekday: 'long', timeZone: 'UTC' })
const shortWeekday = new Intl.DateTimeFormat('ru-RU', { weekday: 'short', timeZone: 'UTC' })
const monthDay = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long', timeZone: 'UTC' })
const fullDate = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'long', timeZone: 'UTC' })
const eventCountRules = new Intl.PluralRules('ru')

// Для переходов по неделям используем календарную дату без сдвигов часового пояса устройства.
const toDate = (iso) => new Date(iso + 'T00:00:00Z')
const toIso = (date) => date.toISOString().slice(0, 10)

export function validDate(iso) {
  if (typeof iso !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return false
  const date = toDate(iso)
  return Number.isFinite(date.valueOf()) && toIso(date) === iso && date.getUTCFullYear() >= 1 && date.getUTCFullYear() < 9999
}

export function calendarTimeIn(timeZone) {
  const values = new Intl.DateTimeFormat('en-GB', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date())
  const parts = Object.fromEntries(values.map(({ type, value }) => [type, value]))
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`
}

export function todayIn(timeZone) {
  return calendarTimeIn(timeZone).slice(0, 10)
}

export function addDays(iso, days) {
  const date = toDate(iso)
  date.setUTCDate(date.getUTCDate() + days)
  return toIso(date)
}

export function monday(iso) {
  return addDays(iso, -((toDate(iso).getUTCDay() + 6) % 7))
}

export const weekday = (iso) => dayName.format(toDate(iso))
export const weekdayShort = (iso) => shortWeekday.format(toDate(iso))
export const dayAndMonth = (iso) => monthDay.format(toDate(iso))
export const dateLong = (iso) => fullDate.format(toDate(iso))
export const dateNumber = (iso) => String(toDate(iso).getUTCDate())
export const timeShort = (value) => value.slice(0, 5)

export function weekLabel(start, end) {
  if (start.slice(0, 7) === end.slice(0, 7)) return `${dateNumber(start)}–${dayAndMonth(end)} ${end.slice(0, 4)}`
  if (start.slice(0, 4) === end.slice(0, 4)) return `${dayAndMonth(start)} – ${dayAndMonth(end)} ${end.slice(0, 4)}`
  return `${dayAndMonth(start)} ${start.slice(0, 4)} – ${dayAndMonth(end)} ${end.slice(0, 4)}`
}

export function eventsCount(count) {
  const forms = { one: 'мероприятие', few: 'мероприятия', many: 'мероприятий' }
  return `${count} ${forms[eventCountRules.select(count)] || forms.many}`
}
