<script setup lang="ts">
const emit = defineEmits<{
  (event: 'back'): void
}>()

withDefaults(
  defineProps<{
    eyebrow: string
    title: string
    description: string
    showBack?: boolean
  }>(),
  { showBack: true },
)
</script>

<template>
  <header class="application-context-bar">
    <div class="context-left">
      <button
        v-if="showBack"
        type="button"
        class="application-back-btn"
        @click="emit('back')"
      >
        <span aria-hidden="true">←</span> 返回申报
      </button>
      <div class="context-title-block">
        <p class="eyebrow">{{ eyebrow }}</p>
        <h1>{{ title }}</h1>
        <p class="context-sub">{{ description }}</p>
      </div>
    </div>
    <div v-if="$slots.actions" class="context-actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<style scoped>
.application-context-bar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px 20px;
  margin-bottom: 14px;
  min-width: 0;
}

.context-left {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  min-width: 0;
  flex: 1 1 420px;
}

.application-back-btn {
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

.application-back-btn:hover {
  border-color: #c9bda9;
  background: var(--color-card);
}

.context-title-block {
  min-width: 0;
}

.context-title-block h1 {
  font-family: var(--font-display);
  font-size: clamp(28px, 3vw, 36px);
  line-height: 1.15;
  letter-spacing: -0.03em;
  font-weight: 700;
}

.context-sub {
  max-width: 820px;
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 15px;
  line-height: 1.55;
}

.context-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  flex: none;
}

@media (max-width: 760px) {
  .context-left {
    flex-direction: column;
    gap: 10px;
  }
  .context-actions {
    justify-content: flex-start;
  }
}
</style>
