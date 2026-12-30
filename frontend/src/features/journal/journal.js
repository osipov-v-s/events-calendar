import { request } from '../../shared/api'
import { saveFile } from '../reports/download'

export const week = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
export const ru = (day) => day.split('-').reverse().join('.')
export const api = (path = '', options) => request('/journal' + path, options)
export const post = (path, body) => api(path, { method: 'POST', body })
export const download = async (path, name) =>
  saveFile(await api(path, { blob: true }), name, 'Журнал внеурочной деятельности')
export const topicText = (topics) => topics.map((t) => t.name + '\t' + t.hours).join('\n')
export function parseTopics(text) {
  return text
    .split(/\r?\n/)
    .map((s) => s.trim())
    .filter(Boolean)
    .map((line) => {
      const parts = line.split(/\t|;(?=\s*\d+$)/)
      const hours = parts.length > 1 ? Number(parts.pop()) : 1
      if (!Number.isInteger(hours) || hours < 1) throw Error('Во второй колонке укажите целое число часов.')
      return { name: parts.join(' ').trim(), hours }
    })
}
export function issue(s) {
  const gaps = []
  if (s.missing_topics) gaps.push('Без темы — ' + s.missing_topics)
  if (s.missing_marks) gaps.push('Нет отметок — ' + s.missing_marks)
  return gaps.join(' · ')
}
