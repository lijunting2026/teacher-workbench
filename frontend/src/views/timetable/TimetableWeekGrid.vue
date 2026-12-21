<script setup lang="ts">
import { computed } from 'vue'

import type { TimetablePeriod, TimetableSlot, TimetableWeekView } from '../../api/timetable'
import {
  addDaysIso,
  monthDay,
  periodShortLabel,
  periodTimeLabel,
  weekPatternLabel,
  weekdayLabel,
} from './timetable-utils'

const props = withDefaults(
  defineProps<{
    view: TimetableWeekView
    scope: 'personal' | 'class'
    dutyBusySlotId?: string | null
  }>(),
  { dutyBusySlotId: null },
)

const emit = defineEmits<{
  (event: 'claim', slot: TimetableSlot): void
  (event: 'release', slot: TimetableSlot): void
}>()

const days = computed<number[]>(() => {
  const hasSaturday = props.view.slots.some((slot) => slot.weekday === 6)
  return hasSaturday ? [1, 2, 3, 4, 5, 6, 7] : [1, 2, 3, 4, 5, 7]
})

const slotMap = computed(() => {
  const map = new Map<string, TimetableSlot[]>()
  for (const slot of props.view.slots) {
    const key = `${slot.weekday}:${slot.period_key}`
    const list = map.get(key)
    if (list) {
      list.push(slot)
    } else {
      map.set(key, [slot])
    }
  }
  return map
})

const claimedDutyTypes = computed(() => {
  const types = new Set<string>()
  for (const slot of props.view.slots) {
    if (slot.is_mine && slot.period_type !== 'regular') {
      types.add(slot.period_type)
    }
  }
  return types
})

function slotsFor(weekday: number, periodKey: string): TimetableSlot[] {
  return slotMap.value.get(`${weekday}:${periodKey}`) ?? []
}

function isToday(weekday: number): boolean {
  return props.view.today_weekday === weekday
}

function dateFor(weekday: number): string {
  return monthDay(addDaysIso(props.view.week_start, weekday - 1))
}

function timeLabel(period: TimetablePeriod): string {
  return periodTimeLabel(period, props.view.slots)
}

function slotBusy(slot: TimetableSlot): boolean {
  return props.dutyBusySlotId === slot.id
}
</script>

<template>
  <div class="week-scroll">
    <div
      class="week-grid"
      :style="{
        gridTemplateColumns: `96px repeat(${days.length}, minmax(132px, 1fr))`,
        minWidth: `${96 + days.length * 140}px`,
      }"
    >
      <div class="grid-corner">节次</div>
      <div
        v-for="day in days"
        :key="`head-${day}`"
        class="day-head"
        :class="{ 'is-today': isToday(day), 'is-sunday': day === 7 }"
      >
        <strong>{{ weekdayLabel(day) }}</strong>
        <span>{{ dateFor(day) }}</span>
        <small v-if="isToday(day)">今天</small>
      </div>

      <template v-for="period in view.periods" :key="period.key">
        <div class="period-cell" :class="{ 'is-special': period.period_type !== 'regular' }">
          <strong>{{ period.label }}</strong>
          <small v-if="timeLabel(period)">{{ timeLabel(period) }}</small>
        </div>

        <div
          v-for="day in days"
          :key="`${period.key}-${day}`"
          class="slot-cell"
          :class="{
            'is-special-row': period.period_type !== 'regular',
            'is-today-column': isToday(day),
          }"
        >
          <template v-if="slotsFor(day, period.key).length">
            <article
              v-for="slot in slotsFor(day, period.key)"
              :key="slot.id"
              class="slot-item"
              :class="{
                'is-mine': slot.is_mine,
                'is-special': slot.period_type !== 'regular',
              }"
            >
              <div class="slot-top">
                <strong>{{ slot.subject_name }}</strong>
                <span v-if="scope === 'class' && slot.is_mine" class="mine-badge">我的课</span>
                <span v-if="slot.week_pattern !== 'all'" class="week-badge">
                  {{ weekPatternLabel(slot.week_pattern) }}
                </span>
              </div>

              <div v-if="scope === 'personal'" class="slot-meta">
                <span class="slot-class">{{ slot.class_name }}</span>
                <span v-if="slot.room">{{ slot.room }}</span>
              </div>
              <div v-else-if="slot.teacher_name || slot.room" class="slot-meta">
                <span v-if="slot.teacher_name">{{ slot.teacher_name }}</span>
                <span v-if="slot.room">{{ slot.room }}</span>
              </div>

              <div
                v-if="scope === 'class' && slot.period_type !== 'regular'"
                class="slot-actions"
              >
                <button
                  v-if="slot.is_mine"
                  type="button"
                  class="mini-btn"
                  :disabled="slotBusy(slot)"
                  @click="emit('release', slot)"
                >
                  {{ slotBusy(slot) ? '处理中…' : '取消认领' }}
                </button>
                <template v-else-if="!slot.teacher_name">
                  <button
                    v-if="!claimedDutyTypes.has(slot.period_type)"
                    type="button"
                    class="mini-btn is-primary"
                    :disabled="slotBusy(slot)"
                    @click="emit('claim', slot)"
                  >
                    {{ slotBusy(slot) ? '处理中…' : `认领${periodShortLabel(slot.period_type)}` }}
                  </button>
                  <span v-else class="duty-note">
                    本周{{ periodShortLabel(slot.period_type) }}已安排
                  </span>
                </template>
              </div>
            </article>
          </template>
          <span v-else class="slot-empty">—</span>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.week-scroll {
  overflow-x: auto;
  padding: 2px 2px 8px;
  scrollbar-width: thin;
}

.week-grid {
  display: grid;
  gap: 8px;
  align-items: stretch;
}

.grid-corner,
.day-head,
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

.day-head {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-height: 54px;
  padding: 6px 8px;
  border: 1px solid var(--color-line);
  background: rgba(245, 241, 232, 0.86);
  color: var(--color-ink-2);
}

.day-head strong {
  font-size: 15px;
  line-height: 1.25;
}

.day-head span {
  color: var(--color-muted);
  font-size: 12.5px;
  line-height: 1.2;
}

.day-head small {
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.18);
  font-size: 11.5px;
  line-height: 1.45;
}

.day-head.is-today {
  border-color: var(--color-primary);
  background: linear-gradient(160deg, #235f55, #184a42);
  color: #fff;
}

.day-head.is-today span,
.day-head.is-today small {
  color: rgba(255, 255, 255, 0.82);
}

.day-head.is-sunday:not(.is-today) {
  background: rgba(251, 243, 229, 0.86);
  border-color: #e2d3b9;
}

.period-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-height: 70px;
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
  min-height: 70px;
  padding: 5px;
  border: 1px solid var(--color-line-soft);
  background: rgba(255, 253, 248, 0.54);
}

.slot-cell.is-special-row {
  border-color: #e7d7bd;
  background: rgba(253, 248, 239, 0.64);
}

.slot-cell.is-today-column {
  background: rgba(220, 235, 229, 0.24);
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
  padding: 8px 9px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.96);
  box-shadow: 0 4px 12px rgba(23, 34, 31, 0.025);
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

.slot-class {
  color: var(--color-primary);
  font-weight: 600;
}

.slot-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  margin-top: 1px;
}

.mini-btn {
  padding: 3px 8px;
  border: 1px solid #d5ccbc;
  border-radius: 7px;
  background: rgba(255, 253, 248, 0.9);
  color: var(--color-ink-2);
  font-size: 12.5px;
  line-height: 1.4;
  font-weight: 600;
  transition:
    background var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out),
    color var(--motion-fast) var(--ease-out);
}

.mini-btn:hover:not(:disabled) {
  border-color: #bfb29c;
  background: #fff;
}

.mini-btn.is-primary {
  border-color: #c8b184;
  background: #f7ecd8;
  color: #79531e;
}

.mini-btn.is-primary:hover:not(:disabled) {
  background: #f1dfc0;
}

.mini-btn:disabled {
  opacity: 0.58;
  cursor: wait;
}

.duty-note {
  color: var(--color-muted-2);
  font-size: 12.5px;
  line-height: 1.4;
}

@media (max-width: 760px) {
  .week-scroll {
    padding-bottom: 10px;
  }
}
</style>
