<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useMessage } from 'naive-ui'

import { ApiError } from '../api/client'
import {
  endStatus,
  extendStatus,
  fetchCurrentStatus,
  fetchStatusOptions,
  switchStatus,
  type StatusCatalog,
  type StatusCurrent,
  type StatusOption,
} from '../api/today'
import AppIcon from './AppIcon.vue'

const message = useMessage()

const rootEl = ref<HTMLElement | null>(null)
const catalog = ref<StatusCatalog | null>(null)
const current = ref<StatusCurrent | null>(null)
const open = ref(false)
const busy = ref(false)
const nowTick = ref(Date.now())

let currentTimer: number | undefined
let tickTimer: number | undefined

const remainingMinutes = computed(() => {
  const endAt = current.value?.end_at
  if (!endAt) {
    return null
  }
  const seconds = Math.floor((new Date(endAt).getTime() - nowTick.value) / 1000)
  return Math.max(0, Math.ceil(seconds / 60))
})

const remainingLabel = computed(() => {
  if (!current.value?.end_at || remainingMinutes.value === null) {
    return ''
  }
  if (remainingMinutes.value <= 0) {
    return '即将结束'
  }
  return `剩余 ${remainingMinutes.value} 分钟`
})

const statusTone = computed(() => {
  const code = current.value?.code ?? 'office'
  if (['teaching', 'evening_study', 'invigilating', 'patrolling'].includes(code)) {
    return 'campus'
  }
  if (['meeting', 'observing', 'research'].includes(code)) {
    return 'meeting'
  }
  if (['resting', 'off_campus'].includes(code)) {
    return 'rest'
  }
  return 'office'
})

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '状态操作失败，请稍后重试'
}

async function loadCatalog(): Promise<void> {
  if (catalog.value) {
    return
  }
  try {
    catalog.value = await fetchStatusOptions()
  } catch {
    // 状态目录加载失败时仍可展示当前状态
  }
}

async function loadCurrent(): Promise<void> {
  try {
    current.value = await fetchCurrentStatus()
    nowTick.value = Date.now()
  } catch {
    // 顶栏状态读取失败不阻塞页面
  }
}

function toggle(): void {
  open.value = !open.value
  if (open.value) {
    void loadCatalog()
  }
}

function close(): void {
  open.value = false
}

function notifyStatusChanged(): void {
  window.dispatchEvent(new CustomEvent('workbench:status-refresh'))
  window.dispatchEvent(new CustomEvent('workbench:notifications-refresh'))
}

async function handleSwitch(option: StatusOption): Promise<void> {
  if (busy.value) {
    return
  }
  busy.value = true
  try {
    current.value = await switchStatus({ status_type: option.code })
    open.value = false
    nowTick.value = Date.now()
    notifyStatusChanged()
    message.success(`已切换到「${option.name}」${option.default_minutes ? `，${option.default_minutes} 分钟后自动恢复` : ''}`)
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busy.value = false
  }
}

async function handleExtend(): Promise<void> {
  if (busy.value) {
    return
  }
  busy.value = true
  try {
    current.value = await extendStatus(10)
    nowTick.value = Date.now()
    notifyStatusChanged()
    message.success('已延长 10 分钟')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busy.value = false
  }
}

async function handleEnd(): Promise<void> {
  if (busy.value) {
    return
  }
  busy.value = true
  try {
    current.value = await endStatus()
    nowTick.value = Date.now()
    notifyStatusChanged()
    message.success('已结束手动状态，恢复自动状态')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busy.value = false
  }
}

function handleDocumentClick(event: MouseEvent): void {
  if (!open.value || !rootEl.value) {
    return
  }
  if (!rootEl.value.contains(event.target as Node)) {
    close()
  }
}

function handleEsc(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    close()
  }
}

onMounted(() => {
  document.addEventListener('pointerdown', handleDocumentClick)
  document.addEventListener('keydown', handleEsc)
  void Promise.all([loadCatalog(), loadCurrent()])
  currentTimer = window.setInterval(() => {
    void loadCurrent()
  }, 60_000)
  tickTimer = window.setInterval(() => {
    nowTick.value = Date.now()
    if (current.value?.end_at) {
      const seconds = (new Date(current.value.end_at).getTime() - nowTick.value) / 1000
      if (seconds <= -2) {
        void loadCurrent()
      }
    }
  }, 15_000)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', handleDocumentClick)
  document.removeEventListener('keydown', handleEsc)
  if (currentTimer !== undefined) {
    window.clearInterval(currentTimer)
  }
  if (tickTimer !== undefined) {
    window.clearInterval(tickTimer)
  }
})
</script>

<template>
  <div ref="rootEl" class="status-wrap">
    <button
      type="button"
      class="status-capsule"
      :class="statusTone"
      :aria-expanded="open"
      aria-haspopup="dialog"
      @click="toggle"
    >
      <span class="capsule-dot" aria-hidden="true"></span>
      <span class="capsule-copy">
        <strong>{{ current?.name ?? '状态' }}</strong>
        <small v-if="current">
          {{ current.source === 'manual' ? '手动' : '自动' }}
          <template v-if="remainingLabel"> · {{ remainingLabel }}</template>
        </small>
      </span>
      <AppIcon name="chevron-down" :size="14" />
    </button>

    <transition name="status-pop">
      <div v-if="open" class="status-popover" role="dialog" aria-label="切换教师状态">
        <div class="pop-head">
          <div class="pop-head-copy">
            <strong>{{ current?.message || '当前状态' }}</strong>
            <p v-if="current?.note">{{ current.note }}</p>
          </div>
          <button type="button" class="icon-btn" aria-label="关闭状态面板" @click="close">
            <AppIcon name="close" :size="14" />
          </button>
        </div>

        <div v-if="current?.manual_active" class="manual-actions">
          <button type="button" class="manual-btn" :disabled="busy" @click="handleExtend">
            延长 10 分钟
          </button>
          <button type="button" class="manual-btn end" :disabled="busy" @click="handleEnd">
            结束手动状态
          </button>
        </div>

        <div v-for="group in catalog?.groups ?? []" :key="group.name" class="status-group">
          <span class="group-label">{{ group.name }}</span>
          <div class="option-grid">
            <button
              v-for="option in group.options"
              :key="option.code"
              type="button"
              class="option-btn"
              :class="{ active: current?.source === 'manual' && current?.code === option.code }"
              :title="option.description"
              :disabled="busy"
              @click="handleSwitch(option)"
            >
              <span>{{ option.name }}</span>
              <small v-if="option.default_minutes">{{ option.default_minutes }}′</small>
            </button>
          </div>
        </div>

        <p class="auto-note">
          {{ catalog?.auto_inference_note || '有个人课表时会自动推断上课/晚修；手动选择优先，到期后自动恢复。' }}
        </p>
      </div>
    </transition>
  </div>
</template>

<style scoped>
.status-wrap {
  position: relative;
}

.status-capsule {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 36px;
  padding: 5px 10px 5px 11px;
  border: 1px solid var(--color-line);
  border-radius: 12px;
  background: rgba(255, 253, 248, 0.84);
  color: var(--color-ink);
  transition:
    border-color var(--motion-fast) var(--ease-out),
    background var(--motion-fast) var(--ease-out),
    box-shadow var(--motion-fast) var(--ease-out);
}

.status-capsule:hover {
  border-color: #c7bba7;
  background: var(--color-card);
  box-shadow: 0 4px 14px rgba(23, 34, 31, 0.07);
}

.capsule-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #2e7567;
  box-shadow: 0 0 0 4px rgba(46, 117, 103, 0.1);
  flex: none;
}

.status-capsule.meeting .capsule-dot {
  background: #b97a2e;
  box-shadow: 0 0 0 4px rgba(185, 122, 46, 0.12);
}

.status-capsule.rest .capsule-dot {
  background: #8d948e;
  box-shadow: 0 0 0 4px rgba(141, 148, 142, 0.12);
}

.capsule-copy {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.25;
}

.capsule-copy strong {
  font-size: 14.5px;
  font-weight: 700;
}

.capsule-copy small {
  color: var(--color-muted);
  font-size: 11.5px;
  white-space: nowrap;
}

.status-popover {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  z-index: 80;
  width: min(380px, calc(100vw - 24px));
  padding: 14px;
  border: 1px solid var(--color-line);
  border-radius: 16px;
  background: var(--color-card);
  box-shadow: 0 22px 60px rgba(15, 32, 28, 0.2);
}

.pop-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--color-line-soft);
}

.pop-head-copy {
  min-width: 0;
}

.pop-head-copy strong {
  display: block;
  font-size: 15px;
  line-height: 1.45;
}

.pop-head-copy p {
  margin-top: 3px;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.5;
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-muted);
  flex: none;
}

.icon-btn:hover {
  background: #f0ebe1;
  color: var(--color-ink);
}

.manual-actions {
  display: flex;
  gap: 7px;
  margin-top: 10px;
}

.manual-btn {
  flex: 1;
  min-height: 32px;
  padding: 5px 9px;
  border: 1px solid var(--color-line);
  border-radius: 9px;
  background: #f7f2e8;
  color: var(--color-ink-2);
  font-size: 13.5px;
  font-weight: 600;
}

.manual-btn:hover:not(:disabled) {
  background: #f0e7d6;
}

.manual-btn.end {
  border-color: #d7c2ba;
  background: #f7eae6;
  color: #8a4136;
}

.status-group {
  margin-top: 11px;
}

.group-label {
  display: block;
  margin-bottom: 5px;
  color: var(--color-muted);
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.option-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.option-btn {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 4px;
  min-height: 33px;
  padding: 5px 6px;
  border: 1px solid var(--color-line-soft);
  border-radius: 9px;
  background: rgba(255, 253, 248, 0.75);
  color: var(--color-ink-2);
  font-size: 14px;
  font-weight: 600;
  line-height: 1.3;
  transition:
    background var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out),
    color var(--motion-fast) var(--ease-out);
}

.option-btn small {
  color: var(--color-muted-2);
  font-size: 11px;
  font-weight: 500;
}

.option-btn:hover:not(:disabled) {
  border-color: #c8bda9;
  background: #fff;
  color: var(--color-primary);
}

.option-btn.active {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

.option-btn.active small {
  color: rgba(255, 255, 255, 0.72);
}

.option-btn:disabled,
.manual-btn:disabled {
  opacity: 0.55;
  cursor: wait;
}

.auto-note {
  margin-top: 11px;
  padding-top: 9px;
  border-top: 1px solid var(--color-line-soft);
  color: var(--color-muted-2);
  font-size: 12.5px;
  line-height: 1.55;
}

.status-pop-enter-active,
.status-pop-leave-active {
  transition:
    opacity var(--motion-fast) var(--ease-out),
    transform var(--motion-fast) var(--ease-out);
}

.status-pop-enter-from,
.status-pop-leave-to {
  opacity: 0;
  transform: translateY(-5px) scale(0.985);
}
</style>
