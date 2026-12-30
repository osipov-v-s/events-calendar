<script setup>
import { ru } from './journal'
defineProps({ programs: Array })
defineEmits(['review'])
</script>
<template>
  <div class="metrics-guide">
    <p>
      <strong>Заполнено отметок</strong>Доля клеток с «+» или «Н» среди всех ожидаемых отметок. На каждом уроке
      учитываются ученики, которые тогда числились в классе.
    </p>
    <p>
      <strong>Полностью отмечено уроков</strong>Доля уроков, где отмечен каждый ученик. Если у 10 учеников было два
      урока и пропущена одна отметка из 20, заполнено 95 % клеток и 50 % уроков.
    </p>
  </div>
  <div class="jr-card control-table">
    <div class="control-grid control-head">
      <span>Педагог и программа</span><span>Класс</span><span>Начало и конец</span><span>Заполнено отметок</span
      ><span>Полностью отмечено уроков</span><span>Контроль</span>
    </div>
    <template v-for="p in programs" :key="p.id">
      <div v-for="s in p.schedules.length ? p.schedules : [null]" :key="s?.id" class="control-grid">
        <RouterLink :to="'/journal/' + p.id"
          ><b>{{ p.teacher }}</b
          ><br />{{ p.name }}</RouterLink
        >
        <RouterLink
          v-if="s"
          class="text-button"
          :to="{ path: '/journal/' + p.id, query: { group: s.id, tab: 'attendance' } }"
          >{{ s.group }} →</RouterLink
        >
        <span v-else>Нет класса</span>
        <span>{{ s ? ru(s.start) + ' — ' + ru(s.end) : 'Нет расписания' }}</span>
        <span
          v-for="[label, percent, n, total] in [
            ['Отметки', s?.marks_percent, s?.filled, s?.expected],
            ['Уроки', s?.hours_percent, s?.marked_hours, s?.hours_due],
          ]"
          :key="label"
        >
          <small>{{ label }} · {{ n || 0 }} из {{ total || 0 }}</small
          ><br /><b :class="percent === 100 ? 'jr-ok' : 'jr-warning'">{{
            percent == null ? '—' : percent + ' %'
          }}</b>
        </span>
        <button class="button staff-action" @click="$emit('review', p, s)">Замечание</button>
      </div>
    </template>
  </div>
</template>
<style scoped>
.metrics-guide {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 290px), 1fr));
  gap: 12px;
  margin: 12px 0;
}
.metrics-guide p {
  padding: 14px 16px;
  background: var(--accent-light);
  border-radius: 12px;
  color: #465677;
  line-height: 1.55;
  font-size: 13px;
}
.metrics-guide strong {
  display: block;
  color: var(--ink);
  margin-bottom: 4px;
}

.control-grid {
  display: grid;
  align-items: center;
  grid-template-columns: 2fr 0.7fr 1fr 1fr 1fr auto;
  gap: 14px;
  padding: 18px;
  border-top: 1px solid #e4e8f0;
  overflow-wrap: anywhere;
  font-size: 0.9rem;
}
.control-grid a {
  color: #344b9b;
  text-decoration: none;
}
.control-head {
  background: #f2f5fb;
  color: #52627d;
  font-weight: 600;
}
.control-head span:last-child {
  min-width: 120px;
}
@media (max-width: 850px) {
  .control-grid {
    grid-template-columns: 1fr 1fr;
  }
  .control-head {
    display: none;
  }
  .control-grid > :first-child,
  .control-grid > :last-child {
    grid-column: 1/-1;
  }
}
</style>
