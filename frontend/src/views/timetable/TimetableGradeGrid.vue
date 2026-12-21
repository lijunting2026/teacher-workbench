<script setup lang="ts">
import { computed } from 'vue'

import type { TimetablePeriod, TimetableSlot, TimetableWeekView } from '../../api/timetable'
import {
  periodTimeLabel,
  weekPatternLabel,
} from './timetable-utils'

const props = defineProps<{
  view: TimetableWeekView
  selectedDay: number
}>()

const columns = computed(() => props.view.classes)

const slotMap = computed(() => {
  const map = new Map<string, TimetableSlot[]>()
  for (const slot of props.view.slots) {
    if (slot.weekday !== props.selectedDay) {
      continue
    }
    const key = `${slot.class_id}:${slot.period_key}`
    const list = map.get(key)
    if (list) {
      list.push(slot)
    } else {
      map.set(key, [slot])
    }
  }
  return map
})

function slotsFor(classId: string, periodKey: string): TimetableSlot[] {
  return slotMap.value.get(`${classId}:${periodKey}`) ?? []
}

function timeLabel(period: TimetablePeriod): string {
  return periodTimeLabel(period, props.view.slots)
}
</script>

<template>
  <div v-if="columns.length" class="grade-scroll">
    <div
      class="grade-grid"
      :style="{
        gridTemplateColumns: `96px repeat(${columns.length}, minmax(132px, 1fr))`,
        minWidth: `${96 + columns.length * 140}px`,
      }"
    >
      <div class="grid-corner">节次</div>
      <div v-for="item in columns" :key="`class-${item.id}`" class="class-head">
        <strong>{{ item.name }}</strong>
        <span>{{ item.grade_name }}</span>
      </div>

      <template v-for="period in view.periods" :key="period.key">
        <div class="period-cell" :class="{ 'is-special': period.period_type !== 'regular' }">
          <strong>{{ period.label }}</strong>
          <small v-if="timeLabel(period)">{{ timeLabel(period) }}</small>
        </div>

        <div
          v-for="item in columns"
          :key="`${period.key}-${item.id}`"
          class="slot-cell"
          :class="{ 'is-special-row': period.period_type !== 'regular' }"
        >
          <template v-if="slotsFor(item.id, period.key).length">
            <article
              v-for="slot in slotsFor(item.id, period.key)"
              :key="slot.id"
              class="slot-item"
              :class="{
                'is-mine': slot.is_mine,
                'is-special': slot.period_type !== 'regular',
              }"
            >
              <div class="slot-top">
                <strong>{{ slot.subject_name }}</strong>
                <span v-if="slot.is_mine" class="mine-badge">我的课</span>
                <span v-if="slot.week_pattern !== 'all'" class="week-badge">
                  {{ weekPatternLabel(slot.week_pattern) }}
                </span>
              </div>
              <div v-if="slot.teacher_name || slot.room" class="slot-meta">
                <span v-if="slot.teacher_name">{{ slot.teacher_name }}</span>
                <span v-if="slot.room">{{ slot.room }}</span>
              </div>
              <div
                v-else-if="slot.period_type !== 'regular'"
                class="slot-meta slot-waiting"
              >
                待认领
              </div>
            </article>
          </template>
          <span v-else class="slot-empty">—</span>
        </div>
      </template>
    </div>
  </div>
  <div v-else class="grade-empty">这个年级还没有可显示的班级课表。</div>
</template>

<style scoped>
.grade-scroll {
  overflow-x: auto;
  padding: 2px 2px 8px;
  scrollbar-width: thin;
}

.grade-grid {
  display: grid;
  gap: 8px;
  align-items: stretch;
}

.grid-corner,
.class-head,
.period-cell,
.slot-cell {
  border-radius: 12px;
}

.grid-corner {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 54px;
  background: var(--color-paper-2);
  color: var(--color-muted);
  font-size: 13.5px;
  font-weight: 700;
}

.class-head {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-height: 54px;
  padding: 6px 8px;
  border: 1px solid var(--color-line);
  background: rgba(245, 241, 232, 0.9);
  color: var(--color-ink-2);
}

.class-head strong {
  font-size: 15px;
  line-height: 1.25;
}

.class-head span {
  color: var(--color-muted);
  font-size: 12.5px;
  line-height: 1.2;
}

.period-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-height: 68px;
  padding: 7px 6px;
  background: rgba(240, 235, 225, 0.84);
  color: var(--color-ink-2);
  text-align: center;
}

.period-cell strong {
  font-size: 14px;
  line-height: 1.3;
}

.period-cell small {
  color: var(--color-muted);
  font-size: 12px;
  line-height: 1.25;
  white-space: nowrap;
}

.period-cell.is-special {
  background: rgba(247, 238, 222, 0.92);
  color: #79531e;
}

.period-cell.is-special small {
  color: #8b6a3a;
}

.slot-cell {
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 68px;
  padding: 5px;
  border: 1px solid var(--color-line-soft);
  background: rgba(255, 253, 248, 0.54);
}

.slot-cell.is-special-row {
  border-color: #e7d7bd;
  background: rgba(253, 248, 239, 0.64);
}

.slot-empty {
  color: #c3bbb0;
  font-size: 15px;
  text-align: center;
}

.slot-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 7px 9px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.96);
}

.slot-item + .slot-item {
  margin-top: 5px;
}

.slot-item.is-special {
  border-style: dashed;
  border-color: #dfc69c;
  background: #fdf8ee;
}

.slot-item.is-mine {
  border-color: #d4b070;
  border-left: 3px solid var(--color-accent);
  background: linear-gradient(150deg, #fffaf0, #f5e7ca);
}

.slot-item.is-special.is-mine {
  border-style: solid;
}

.slot-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}

.slot-top strong {
  color: var(--color-ink);
  font-size: 15px;
  line-height: 1.35;
  font-weight: 700;
}

.mine-badge,
.week-badge {
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 11.5px;
  line-height: 1.5;
  white-space: nowrap;
}

.mine-badge {
  background: rgba(185, 122, 46, 0.14);
  color: #7f561e;
  font-weight: 600;
}

.week-badge {
  background: #e9e3d8;
  color: #6b6358;
}

.slot-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 7px;
  color: var(--color-muted);
  font-size: 12.5px;
  line-height: 1.45;
}

.slot-waiting {
  color: #a08458;
}

.grade-empty {
  padding: 28px 18px;
  border: 1px dashed var(--color-line);
  border-radius: var(--radius-md);
  color: var(--color-muted);
  font-size: 15px;
  text-align: center;
}
</style>
