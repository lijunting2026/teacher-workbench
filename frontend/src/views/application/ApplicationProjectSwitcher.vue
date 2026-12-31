<script setup lang="ts">
import type { ApplicationProject } from '../../api/application'

defineProps<{
  projects: ApplicationProject[]
  modelValue: string
}>()

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void
}>()

function onChange(event: Event): void {
  const target = event.target as HTMLSelectElement
  emit('update:modelValue', target.value)
}
</script>

<template>
  <label v-if="projects.length > 0" class="application-project-switcher">
    <span>当前申报项目</span>
    <select class="cls-select" :value="modelValue" @change="onChange">
      <option v-for="item in projects" :key="item.id" :value="item.id">
        {{ item.name }}（{{ item.status_label }}）
      </option>
    </select>
  </label>
</template>

<style scoped>
.application-project-switcher {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--color-muted);
  font-size: 14px;
  font-weight: 600;
  min-width: 0;
}

.application-project-switcher .cls-select {
  width: min(360px, 46vw);
  min-width: 200px;
}
</style>
