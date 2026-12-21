<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useMessage } from 'naive-ui'

import { ApiError } from '../api/client'
import {
  dismissNotificationToday,
  fetchNotifications,
  readAllNotifications,
  readNotification,
  snoozeNotification,
  type NotificationItem,
} from '../api/today'
import AppIcon from './AppIcon.vue'

const message = useMessage()

const rootEl = ref<HTMLElement | null>(null)
const open = ref(false)
const loading = ref(false)
const busyId = ref<string | null>(null)
const busyAll = ref(false)
const items = ref<NotificationItem[]>([])
const unreadCount = ref(0)
const queuedCount = ref(0)
let pollTimer: number | undefined

const badgeLabel = computed(() => (unreadCount.value > 99 ? '99+' : String(unreadCount.value)))

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '通知操作失败，请稍后重试'
}

function parseTime(value: string): Date | null {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

function formatTime(value: string): string {
  const date = parseTime(value)
  if (!date) {
    return ''
  }
  const now = new Date()
  const sameDay =
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate()
  const time = date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })
  if (sameDay) {
    return time
  }
  return `${date.getMonth() + 1}月${date.getDate()}日 ${time}`
}

function iconFor(item: NotificationItem): string {
  if (item.source === 'weather') {
    return 'cloud'
  }
  if (item.notify_type === 'late_night' || item.notify_type === 'late_night_hard') {
    return 'clock'
  }
  if (item.source === 'wellness') {
    return 'activity'
  }
  return 'bell'
}

function statusLabel(item: NotificationItem): string {
  if (item.status === 'queued') {
    return '静默队列'
  }
  if (item.status === 'snoozed') {
    return '稍后提醒'
  }
  if (item.status === 'dismissed_today') {
    return '今日已关闭'
  }
  if (item.status === 'read') {
    return '已读'
  }
  if (item.status === 'done') {
    return '已完成'
  }
  return ''
}

async function load(): Promise<void> {
  if (loading.value) {
    return
  }
  loading.value = true
  try {
    const data = await fetchNotifications()
    items.value = data.items
    unreadCount.value = data.unread_count
    queuedCount.value = data.queued_count
  } catch {
    // 通知读取失败不打断主操作
  } finally {
    loading.value = false
  }
}

function toggle(): void {
  open.value = !open.value
  if (open.value) {
    void load()
  }
}

function close(): void {
  open.value = false
}

async function markRead(item: NotificationItem): Promise<void> {
  if (busyId.value) {
    return
  }
  busyId.value = item.id
  try {
    await readNotification(item.id)
    await load()
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busyId.value = null
  }
}

async function snooze(item: NotificationItem): Promise<void> {
  if (busyId.value) {
    return
  }
  busyId.value = item.id
  try {
    await snoozeNotification(item.id, 10)
    await load()
    message.success('10 分钟后再次提醒')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busyId.value = null
  }
}

async function dismissToday(item: NotificationItem): Promise<void> {
  if (busyId.value) {
    return
  }
  busyId.value = item.id
  try {
    await dismissNotificationToday(item.id)
    await load()
    message.success('今天不再提醒这一条')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busyId.value = null
  }
}

async function markAllRead(): Promise<void> {
  if (busyAll.value || unreadCount.value === 0) {
    return
  }
  busyAll.value = true
  try {
    await readAllNotifications()
    await load()
    message.success('全部标为已读')
  } catch (error) {
    message.error(errorMessage(error))
  } finally {
    busyAll.value = false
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

function handleRefreshEvent(): void {
  void load()
}

onMounted(() => {
  document.addEventListener('pointerdown', handleDocumentClick)
  document.addEventListener('keydown', handleEsc)
  window.addEventListener('workbench:notifications-refresh', handleRefreshEvent)
  void load()
  pollTimer = window.setInterval(() => {
    void load()
  }, 60_000)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', handleDocumentClick)
  document.removeEventListener('keydown', handleEsc)
  window.removeEventListener('workbench:notifications-refresh', handleRefreshEvent)
  if (pollTimer !== undefined) {
    window.clearInterval(pollTimer)
  }
})
</script>

<template>
  <div ref="rootEl" class="notice-wrap">
    <button
      type="button"
      class="notice-trigger"
      :class="{ active: open }"
      :aria-expanded="open"
      aria-label="通知中心"
      title="通知中心"
      @click="toggle"
    >
      <AppIcon name="bell" :size="19" />
      <span v-if="unreadCount > 0" class="notice-badge">{{ badgeLabel }}</span>
    </button>

    <transition name="notice-pop">
      <div v-if="open" class="notice-panel" role="dialog" aria-label="通知中心">
        <header class="panel-head">
          <div class="panel-title">
            <strong>通知中心</strong>
            <span v-if="queuedCount > 0" class="queue-chip">静默队列 {{ queuedCount }}</span>
          </div>
          <div class="panel-actions">
            <button
              v-if="unreadCount > 0"
              type="button"
              class="text-btn"
              :disabled="busyAll"
              @click="markAllRead"
            >
              全部已读
            </button>
            <button type="button" class="icon-btn" aria-label="关闭通知中心" @click="close">
              <AppIcon name="close" :size="14" />
            </button>
          </div>
        </header>

        <div v-if="loading && !items.length" class="panel-empty">正在读取通知…</div>
        <div v-else-if="!items.length" class="panel-empty">
          <AppIcon name="bell" :size="22" />
          <span>暂时没有提醒，专注当下就好。</span>
        </div>
        <div v-else class="notice-list">
          <article
            v-for="item in items"
            :key="item.id"
            class="notice-item"
            :class="{
              unread: item.status === 'unread',
              queued: item.status === 'queued',
              high: item.priority === 'high',
            }"
          >
            <span class="item-icon">
              <AppIcon :name="iconFor(item)" :size="16" />
            </span>
            <div class="item-main">
              <div class="item-head">
                <strong>{{ item.title }}</strong>
                <span v-if="item.priority === 'high'" class="priority-chip">优先</span>
                <span v-if="statusLabel(item)" class="state-chip">{{ statusLabel(item) }}</span>
              </div>
              <p v-if="item.body">{{ item.body }}</p>
              <div class="item-meta">
                <time>{{ formatTime(item.created_at) }}</time>
                <span v-if="item.status === 'snoozed' && item.snooze_until">
                  至 {{ formatTime(item.snooze_until) }}
                </span>
              </div>
              <div v-if="item.status === 'unread' || item.status === 'snoozed' || item.status === 'queued'" class="item-actions">
                <button
                  type="button"
                  class="mini-btn"
                  :disabled="busyId === item.id"
                  @click="markRead(item)"
                >
                  已读
                </button>
                <button
                  v-if="item.status !== 'queued'"
                  type="button"
                  class="mini-btn"
                  :disabled="busyId === item.id"
                  @click="snooze(item)"
                >
                  稍后 10 分钟
                </button>
                <button
                  v-if="item.status !== 'queued'"
                  type="button"
                  class="mini-btn danger"
                  :disabled="busyId === item.id"
                  @click="dismissToday(item)"
                >
                  今天关闭
                </button>
              </div>
            </div>
          </article>
        </div>
      </div>
    </transition>
  </div>
</template>

<style scoped>
.notice-wrap {
  position: relative;
}

.notice-trigger {
  position: relative;
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 11px;
  background: rgba(255, 253, 248, 0.82);
  color: var(--color-ink-2);
  transition:
    background var(--motion-fast) var(--ease-out),
    border-color var(--motion-fast) var(--ease-out),
    color var(--motion-fast) var(--ease-out);
}

.notice-trigger:hover,
.notice-trigger.active {
  border-color: #c7bba7;
  background: var(--color-card);
  color: var(--color-primary);
}

.notice-badge {
  position: absolute;
  top: -5px;
  right: -5px;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border: 2px solid var(--color-paper);
  border-radius: 999px;
  background: #a75043;
  color: #fff;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 14px;
  text-align: center;
}

.notice-panel {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  z-index: 85;
  width: min(400px, calc(100vw - 24px));
  max-height: min(560px, calc(100vh - 100px));
  display: flex;
  flex-direction: column;
  border: 1px solid var(--color-line);
  border-radius: 16px;
  background: var(--color-card);
  box-shadow: 0 22px 60px rgba(15, 32, 28, 0.2);
  overflow: hidden;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--color-line-soft);
  background: rgba(248, 243, 233, 0.7);
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.panel-title strong {
  font-size: 16px;
}

.queue-chip,
.priority-chip,
.state-chip {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.55;
  white-space: nowrap;
}

.queue-chip {
  background: var(--color-accent-soft);
  color: #7c551f;
}

.panel-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.text-btn {
  padding: 4px 8px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-primary);
  font-size: 13.5px;
  font-weight: 600;
}

.text-btn:hover:not(:disabled) {
  background: var(--color-primary-soft);
}

.text-btn:disabled {
  opacity: 0.5;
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
}

.icon-btn:hover {
  background: #ece5d8;
  color: var(--color-ink);
}

.panel-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 30px 16px;
  color: var(--color-muted);
  font-size: 14.5px;
  text-align: center;
}

.notice-list {
  overflow-y: auto;
  padding: 8px;
  scrollbar-width: thin;
}

.notice-item {
  display: flex;
  gap: 10px;
  padding: 10px;
  border: 1px solid transparent;
  border-radius: 12px;
}

.notice-item + .notice-item {
  margin-top: 4px;
}

.notice-item.unread {
  border-color: #d8e6df;
  background: rgba(234, 244, 239, 0.58);
}

.notice-item.high {
  border-color: #ead2c9;
  background: rgba(250, 237, 232, 0.66);
}

.notice-item.queued {
  opacity: 0.82;
}

.item-icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  flex: none;
}

.notice-item.high .item-icon {
  background: var(--color-danger-soft);
  color: var(--color-danger);
}

.item-main {
  min-width: 0;
  flex: 1;
}

.item-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
}

.item-head strong {
  color: var(--color-ink);
  font-size: 14.5px;
  line-height: 1.45;
}

.priority-chip {
  background: var(--color-danger-soft);
  color: #8b3e33;
}

.state-chip {
  background: #ece6da;
  color: #6b6357;
}

.item-main p {
  margin-top: 4px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.55;
}

.item-meta {
  display: flex;
  gap: 8px;
  margin-top: 4px;
  color: var(--color-muted-2);
  font-size: 12px;
}

.item-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 7px;
}

.mini-btn {
  min-height: 27px;
  padding: 3px 8px;
  border: 1px solid var(--color-line);
  border-radius: 8px;
  background: var(--color-card);
  color: var(--color-ink-2);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.4;
}

.mini-btn:hover:not(:disabled) {
  border-color: #c8bda9;
  background: #f8f3e9;
}

.mini-btn.danger {
  color: #8b4136;
}

.mini-btn:disabled {
  opacity: 0.5;
  cursor: wait;
}

.notice-pop-enter-active,
.notice-pop-leave-active {
  transition:
    opacity var(--motion-fast) var(--ease-out),
    transform var(--motion-fast) var(--ease-out);
}

.notice-pop-enter-from,
.notice-pop-leave-to {
  opacity: 0;
  transform: translateY(-5px) scale(0.985);
}
</style>
