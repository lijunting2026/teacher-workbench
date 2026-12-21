<script setup lang="ts">
import type { ClassSummary } from '../api/classroom'

const emit = defineEmits<{
  (event: 'back'): void
  (event: 'update:classId', value: string): void
}>()

withDefaults(
  defineProps<{
    eyebrow: string
    title: string
    description: string
    classes: ClassSummary[]
    classId: string
    showBack?: boolean
  }>(),
  { showBack: true },
)


function handleClassChange(event: Event): void {
  const target = event.target as HTMLSelectElement
  emit('update:classId', target.value)
}
</script>

<template>
  <header class="class-top">
    <div class="top-left">
      <button v-if="showBack" type="button" class="back-btn" @click="emit('back')">
        <span aria-hidden="true">←</span> 返回班级
      </button>
      <div class="title-block">
        <p class="eyebrow">{{ eyebrow }}</p>
        <h1>{{ title }}</h1>
        <p class="sub">{{ description }}</p>
      </div>
    </div>
    <div class="top-right">
      <label class="class-picker">
        <span>当前班级</span>
        <select :value="classId" aria-label="切换当前班级" @change="handleClassChange">
          <option v-if="!classes.length" value="">暂无班级</option>
          <option v-for="item in classes" :key="item.id" :value="item.id">
            {{ item.name }}（{{ item.student_count }} 人）
          </option>
        </select>
      </label>
      <div v-if="$slots.actions" class="top-actions">
        <slot name="actions" />
      </div>
    </div>
  </header>
</template>

<style scoped>
.class-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px 20px;
  margin-bottom: 14px;
  min-width: 0;
}

.top-left {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  min-width: 0;
  flex: 1 1 420px;
}

.back-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 38px;
  padding: 6px 12px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.76);
  color: var(--color-ink-2);
  font-size: 14.5px;
  font-weight: 600;
  white-space: nowrap;
  flex: none;
  transition:
    background var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out);
}

.back-btn:hover {
  border-color: #c9bda9;
  background: var(--color-card);
}

.title-block {
  min-width: 0;
}

.title-block h1 {
  font-family: var(--font-display);
  font-size: clamp(28px, 3vw, 36px);
  line-height: 1.15;
  letter-spacing: -0.03em;
  font-weight: 700;
}

.title-block .sub {
  max-width: 760px;
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.55;
}

.top-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px 10px;
  flex: none;
}

.class-picker {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 38px;
  padding: 4px 8px 4px 11px;
  border: 1px solid #d3c6b1;
  border-radius: 10px;
  background: rgba(255, 253, 248, 0.86);
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.4;
  white-space: nowrap;
}

.class-picker select {
  min-height: 30px;
  max-width: 190px;
  padding: 3px 6px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--color-ink);
  font-size: 14.5px;
  font-weight: 700;
}

.top-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

@media (max-width: 760px) {
  .class-top {
    flex-direction: column;
  }
  .top-left {
    flex: none;
    flex-direction: column;
  }
  .top-right {
    justify-content: flex-start;
  }
}
</style>
