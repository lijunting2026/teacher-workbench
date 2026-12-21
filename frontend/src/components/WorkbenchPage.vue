<script setup lang="ts">
import AppIcon from './AppIcon.vue'
import type { WorkbenchItem } from '../types/workbench'

const emit = defineEmits<{ (event: 'select', key: string): void }>()

withDefaults(
  defineProps<{
    eyebrow: string
    title: string
    description: string
    items: WorkbenchItem[]
    notice?: string
  }>(),
  { notice: '' },
)

function handleSelect(item: WorkbenchItem): void {
  if (item.clickable) {
    emit('select', item.key)
  }
}
</script>

<template>
  <section class="workbench-page">
    <header class="workbench-head">
      <div>
        <p class="eyebrow">{{ eyebrow }}</p>
        <h1>{{ title }}</h1>
        <p class="sub">{{ description }}</p>
      </div>
    </header>

    <p v-if="notice" class="workbench-notice">{{ notice }}</p>

    <div class="work-item-grid">
      <article
        v-for="item in items"
        :key="item.key"
        class="work-item"
        :class="[
          item.tone === 'weather' ? 'tone-weather' : '',
          { 'is-emphasized': item.emphasized, 'is-clickable': item.clickable },
        ]"
        :role="item.clickable ? 'button' : undefined"
        :tabindex="item.clickable ? 0 : undefined"
        @click="handleSelect(item)"
        @keydown.enter="handleSelect(item)"
        @keydown.space.prevent="handleSelect(item)"
      >
        <div class="work-item-head">
          <span class="work-item-icon"><AppIcon :name="item.icon ?? 'dot'" :size="19" /></span>
          <span class="work-item-status">{{ item.status ?? '后续接入' }}</span>
        </div>
        <h2>{{ item.title }}</h2>
        <p>{{ item.description }}</p>
        <div class="work-item-foot">
          <span>{{ item.meta ?? '工作项' }}</span>
          <span class="work-item-action">{{ item.action ?? '后续切片接入' }}</span>
        </div>
      </article>
    </div>
  </section>
</template>
