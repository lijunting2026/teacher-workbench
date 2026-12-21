<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useMessage } from 'naive-ui'

import { ApiError } from '../api/client'
import { fetchWeeklyBrief, type WeeklyBrief } from '../api/today'
import AppIcon from './AppIcon.vue'

const emit = defineEmits<{
  (event: 'close'): void
}>()

const message = useMessage()
const brief = ref<WeeklyBrief | null>(null)
const loading = ref(true)
const error = ref('')
const copied = ref(false)

function close(): void {
  emit('close')
}

function handleEsc(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    close()
  }
}

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    brief.value = await fetchWeeklyBrief()
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '周简报生成失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function copyMarkdown(): Promise<void> {
  if (!brief.value) {
    return
  }
  const text = brief.value.summary_text
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      const textarea = document.createElement('textarea')
      textarea.value = text
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      const ok = document.execCommand('copy')
      document.body.removeChild(textarea)
      if (!ok) {
        throw new Error('copy failed')
      }
    }
    copied.value = true
    window.setTimeout(() => {
      copied.value = false
    }, 1800)
    message.success('已复制 Markdown')
  } catch {
    message.error('复制失败，请手动选择文本')
  }
}

function exportMarkdown(): void {
  if (!brief.value) {
    return
  }
  const blob = new Blob([brief.value.summary_text], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `本周工作简报-${brief.value.week_start}.md`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
  message.success('已导出 Markdown')
}

function formatGenerated(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
}

onMounted(() => {
  document.addEventListener('keydown', handleEsc)
  void load()
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleEsc)
})
</script>

<template>
  <Teleport to="body">
    <div class="modal-backdrop" @click.self="close">
      <section class="brief-modal" role="dialog" aria-modal="true" aria-label="本周工作简报">
        <header class="modal-head">
          <div>
            <p class="eyebrow">WEEKLY BRIEF · 周工作简报</p>
            <h2>本周工作简报</h2>
            <p v-if="brief" class="head-meta">
              第 {{ brief.week_number }} 周 · {{ brief.week_start }} 至 {{ brief.week_end }} ·
              生成于 {{ formatGenerated(brief.generated_at) }}
            </p>
          </div>
          <button type="button" class="icon-btn" aria-label="关闭周简报" @click="close">
            <AppIcon name="close" :size="16" />
          </button>
        </header>

        <div class="modal-body">
          <div v-if="loading" class="state-box">正在根据本周真实记录凝练简报…</div>
          <div v-else-if="error" class="state-box error" role="alert">
            <span>{{ error }}</span>
            <button type="button" class="btn ghost" @click="load">重试</button>
          </div>
          <template v-else-if="brief">
            <p class="brief-notice" :class="{ warning: !brief.is_sufficient }">
              {{ brief.message }}
            </p>

            <div class="section-list">
              <article v-for="section in brief.sections" :key="section.key" class="brief-section">
                <div class="section-head">
                  <h3>{{ section.title }}</h3>
                  <span class="count-chip">{{ section.count }}</span>
                </div>
                <p class="section-summary">{{ section.summary }}</p>
                <ul v-if="section.items.length" class="item-list">
                  <li v-for="(item, index) in section.items" :key="index">{{ item }}</li>
                </ul>
              </article>
            </div>

            <details class="markdown-box">
              <summary>查看 Markdown 原文</summary>
              <pre>{{ brief.summary_text }}</pre>
            </details>
          </template>
        </div>

        <footer class="modal-foot">
          <button type="button" class="btn ghost" @click="close">关闭</button>
          <button type="button" class="btn" :disabled="!brief" @click="copyMarkdown">
            {{ copied ? '已复制' : '复制 Markdown' }}
          </button>
          <button type="button" class="btn primary" :disabled="!brief" @click="exportMarkdown">
            导出 .md
          </button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(12, 25, 22, 0.44);
  backdrop-filter: blur(3px);
}

.brief-modal {
  width: min(760px, 100%);
  max-height: min(88vh, 780px);
  display: flex;
  flex-direction: column;
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: 20px;
  background: var(--color-card);
  box-shadow: 0 30px 90px rgba(6, 18, 15, 0.32);
  overflow: hidden;
}

.modal-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 22px 14px;
  border-bottom: 1px solid var(--color-line-soft);
  background: linear-gradient(140deg, #fffdf8, #f2ecdf);
}

.modal-head .eyebrow {
  margin-bottom: 3px;
}

.modal-head h2 {
  font-family: var(--font-display);
  font-size: 24px;
  line-height: 1.25;
}

.head-meta {
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.5;
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 9px;
  background: rgba(255, 253, 248, 0.8);
  color: var(--color-muted);
  flex: none;
}

.icon-btn:hover {
  color: var(--color-ink);
  background: #fff;
}

.modal-body {
  padding: 16px 22px 18px;
  overflow-y: auto;
}

.state-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 30px 16px;
  color: var(--color-muted);
  font-size: 15px;
  text-align: center;
}

.state-box.error {
  border: 1px solid #e5c4bd;
  border-radius: 12px;
  background: var(--color-danger-soft);
  color: #813c31;
  text-align: left;
}

.brief-notice {
  padding: 9px 12px;
  border: 1px solid #d5e3dc;
  border-radius: 10px;
  background: var(--color-primary-soft);
  color: #28564d;
  font-size: 14px;
  line-height: 1.55;
}

.brief-notice.warning {
  border-color: #e6d3b3;
  background: #fcf4e5;
  color: #835b22;
}

.section-list {
  display: grid;
  gap: 10px;
  margin-top: 12px;
}

.brief-section {
  padding: 12px 14px;
  border: 1px solid var(--color-line-soft);
  border-radius: 13px;
  background: rgba(255, 253, 248, 0.72);
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.section-head h3 {
  font-size: 16px;
  line-height: 1.4;
}

.count-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 26px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--color-accent-soft);
  color: #7c551f;
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1.55;
}

.section-summary {
  margin-top: 4px;
  color: var(--color-muted);
  font-size: 14px;
  line-height: 1.55;
}

.item-list {
  margin: 7px 0 0;
  padding-left: 18px;
  color: var(--color-ink-2);
  font-size: 14.5px;
  line-height: 1.65;
}

.markdown-box {
  margin-top: 12px;
  padding: 9px 12px;
  border: 1px solid var(--color-line-soft);
  border-radius: 11px;
  background: #f8f4eb;
}

.markdown-box summary {
  color: var(--color-muted);
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
}

.markdown-box pre {
  margin: 10px 0 0;
  padding: 10px;
  border-radius: 8px;
  background: #fffdf8;
  color: var(--color-ink-2);
  font-family: Consolas, "Microsoft YaHei", monospace;
  font-size: 13px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

.modal-foot {
  display: flex;
  justify-content: flex-end;
  gap: 9px;
  padding: 13px 22px 16px;
  border-top: 1px solid var(--color-line-soft);
  background: rgba(246, 241, 231, 0.72);
}

.btn {
  min-height: 36px;
  padding: 6px 14px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: var(--color-card);
  color: var(--color-ink-2);
  font-size: 14.5px;
  font-weight: 600;
}

.btn:hover:not(:disabled) {
  background: #fff;
}

.btn.ghost {
  background: transparent;
}

.btn.primary {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

.btn.primary:hover:not(:disabled) {
  background: var(--color-primary-2);
}

.btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

@media (max-width: 620px) {
  .modal-head,
  .modal-body,
  .modal-foot {
    padding-left: 16px;
    padding-right: 16px;
  }
}
</style>
